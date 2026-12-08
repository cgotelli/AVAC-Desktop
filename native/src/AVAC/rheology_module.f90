! rheology_module.f90 for AVAC 4: version = 4.5
module rheology_module
    !
    ! Basal friction laws, altitude-zoned parameters and run options of AVAC.
    !
    !   imodel = 1  Coulomb:          tau = mu * sigma
    !   imodel = 2  Voellmy:          tau = mu * sigma + rho * g / xi * speed^2
    !   imodel = 3  cohesive Voellmy: tau = C + mu * sigma + rho * g / xi * speed^2
    !
    ! All the variables below are set once by setprob.f90.  They are shared
    ! through this module, not through a COMMON block: in AVAC 4.3 rho and mu
    ! were read into local variables and never copied into the COMMON block.
    !
    implicit none
    save

    ! Grid spacings and time step of the current AMR level, set by b4step2 for rpn2
    real(kind=8) :: dx_avac = 1.d0
    real(kind=8) :: dy_avac = 1.d0
    real(kind=8) :: dt_avac = 1.d0
!$omp threadprivate(dx_avac, dy_avac, dt_avac)

    real(kind=8) :: rho_rh    = 0.d0
    integer      :: imodel_rh = 0

    ! Options of the dictionary 'computation' (AVAC_parameters.yaml)
    logical :: slope_correction_rh     = .false.
    logical :: curvature_correction_rh = .false.
    real(kind=8) :: static_increase_rh = 0.d0   ! relative increase of mu at rest

    ! Numerical switches
    logical :: use_fwave_positivity_limiter = .false.  ! read by step2 and flux2fw
    logical :: conserve_depth_amr           = .true.   ! read by filpatch, filval and update

    ! Altitude zones: zone k applies for z_breaks(k-1) <= z_bed < z_breaks(k)
    integer                   :: n_zones_rh = 1
    real(kind=8), allocatable :: z_breaks_rh(:)  ! n_zones-1 altitudes (m), ascending
    real(kind=8), allocatable :: mu_zones_rh(:)  ! Coulomb coefficients
    real(kind=8), allocatable :: xi_zones_rh(:)  ! Voellmy coefficients (m/s^2)
    real(kind=8), allocatable :: C_zones_rh(:)   ! cohesions (Pa)

contains

    ! Friction parameters for a given bed elevation
    subroutine get_mu_xi(z_bed, mu_out, xi_out, C_out)
        real(kind=8), intent(in)  :: z_bed
        real(kind=8), intent(out) :: mu_out, xi_out, C_out
        integer :: k

        k = 1
        do while (k < n_zones_rh)
            if (z_bed < z_breaks_rh(k)) exit
            k = k + 1
        end do
        mu_out = mu_zones_rh(k)
        xi_out = xi_zones_rh(k)
        C_out  = C_zones_rh(k)
    end subroutine get_mu_xi

    ! ------------------------------------------------------------------
    ! Coulomb friction (and cohesion) at the interface between two cells.
    !
    ! GeoClaw moves the snow under the slope of its free surface, then applies
    ! friction.  A deposit that friction should hold moves a little at each
    ! time step, and never stops.  Friction is therefore included in the
    ! Riemann problem, as an additional jump of the bed elevation ("apparent
    ! topography", Bouchut, 2004; see also D-Claw, George & Iverson, 2014).  It is limited to
    ! what stops the flow during the time step: below the Coulomb threshold,
    ! slope and friction cancel exactly, and nothing moves.
    !
    ! Input (n: direction normal to the interface, t: along the interface)
    !   h_wet, un, ut : depth of the wet side, velocity
    !   sn, st        : slope of the free surface
    !   bn, bt        : slope of the bed
    !   mu, C, grav, dn, dt
    ! Output
    !   jump : elevation to add to the bed on the side of increasing n
    !   held : friction is large enough to stop the flow in one time step
    !
    ! slope_correction (Hergarten & Robl, 2015): with phi the bed slope and psi
    ! the bed slope in the flow direction, gravity is multiplied by cos(phi)^2
    ! and friction by cos(phi)*cos(psi).  Without the option, phi = psi = 0.
    ! ------------------------------------------------------------------
    pure subroutine interface_friction(h_wet, un, ut, sn, st, bn, bt, mu, C, grav, dn, dt, jump, held)
        real(kind=8), intent(in)  :: h_wet, un, ut, sn, st, bn, bt, mu, C, grav, dn, dt
        real(kind=8), intent(out) :: jump
        logical,      intent(out) :: held
        real(kind=8) :: cos2, cos_psi, tn, tt, tm, friction

        jump = 0.d0
        held = .true.
        cos2 = 1.d0
        if (slope_correction_rh) cos2 = 1.d0 / (1.d0 + bn**2 + bt**2)

        ! acceleration that would stop the flow, or keep it at rest
        tn = un/dt - grav*cos2*sn
        tt = ut/dt - grav*cos2*st
        tm = dsqrt(tn**2 + tt**2)
        if (tm == 0.d0) return

        cos_psi = 1.d0
        if (slope_correction_rh) cos_psi = 1.d0 / dsqrt(1.d0 + ((tn*bn + tt*bt)/tm)**2)
        friction = mu * grav * dsqrt(cos2) * cos_psi
        ! static friction larger than dynamic friction (option)
        friction = friction * (1.d0 + static_increase_rh * max(0.d0, 1.d0 - dsqrt(un**2+ut**2)/0.5d0))
        if (imodel_rh == 3) friction = friction + C * cos_psi / (rho_rh * h_wet * dsqrt(cos2))

        held = friction >= tm
        jump = -(grav*(1.d0-cos2)*sn - tn*min(1.d0, friction/tm)) * dn / grav
    end subroutine interface_friction

    ! ------------------------------------------------------------------
    ! Coefficients a and b of d|v|/dt = -a - b*|v|^2 in src2, where |v| is the
    ! horizontal speed and h the vertical flow depth: Voellmy turbulent drag,
    ! and change of the normal load due to terrain curvature.
    !
    ! curvature_correction (Fischer et al., 2012): the normal load is
    ! g + kappa*|v|^2 instead of g, kappa being the bed curvature in the flow
    ! direction.  It cannot become negative (loss of contact on a crest).
    ! ------------------------------------------------------------------
    pure subroutine drag_coefficients(h, u, v, bx, by, kappa, mu, xi, grav, a, b)
        real(kind=8), intent(in)  :: h, u, v, bx, by, kappa, mu, xi, grav
        real(kind=8), intent(out) :: a, b
        real(kind=8) :: cos_phi, cos_psi

        cos_phi = 1.d0
        cos_psi = 1.d0
        if (slope_correction_rh) then
            cos_phi = 1.d0 / dsqrt(1.d0 + bx**2 + by**2)
            cos_psi = 1.d0 / dsqrt(1.d0 + (u*bx + v*by)**2/(u**2 + v**2))
        end if
        a = 0.d0
        if (curvature_correction_rh) a = mu * max(-grav, kappa*(u**2 + v**2)) * cos_phi * cos_psi
        b = 0.d0
        if (imodel_rh >= 2) b = grav / (xi * h * cos_phi * cos_psi)
    end subroutine drag_coefficients

    ! ------------------------------------------------------------------
    ! Exact solution of d(speed)/dt = -a - b*speed^2 after dt (b >= 0).
    ! The speed reaches exactly zero in finite time when a > 0.
    ! ------------------------------------------------------------------
    pure function speed_after(speed, dt, a, b) result(speed_new)
        real(kind=8), intent(in) :: speed, dt, a, b
        real(kind=8) :: speed_new, scale, phase, terminal, decay

        if (b <= 0.d0) then
            speed_new = max(0.d0, speed - a*dt)
        else if (a > 0.d0) then
            scale = dsqrt(b/a)
            phase = datan(speed*scale) - dsqrt(a*b)*dt
            speed_new = 0.d0
            if (phase > 0.d0) speed_new = dtan(phase) / scale
        else if (a < 0.d0) then
            terminal = dsqrt(-a/b)
            decay    = dexp(-2.d0*dsqrt(-a*b)*dt)
            speed_new = terminal * ((speed + terminal) + (speed - terminal)*decay) &
                                 / ((speed + terminal) - (speed - terminal)*decay)
        else
            speed_new = speed / (1.d0 + b*speed*dt)
        end if
    end function speed_after

end module rheology_module
