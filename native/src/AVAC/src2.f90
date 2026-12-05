! src2.f90 for AVAC 4: version = 4.5
subroutine src2(meqn,mbc,mx,my,xlower,ylower,dx,dy,q,maux,aux,t,dt)

    ! Turbulent drag of the Voellmy model, and effect of curvature on friction.
    ! The equation d|v|/dt = -a - b*|v|^2 is solved exactly over the time step.
    ! The Coulomb friction is not here: it is included in the Riemann problem
    ! (rpn2_geoclaw.f), so that deposits come to an exact stop.

    use geoclaw_module, only: g => grav, dry_tolerance
    use geoclaw_module, only: friction_forcing, friction_depth
    use rheology_module

    implicit none

    integer, intent(in) :: meqn, mbc, mx, my, maux
    real(kind=8), intent(in) :: xlower, ylower, dx, dy, t, dt
    real(kind=8), intent(inout) :: q(meqn,1-mbc:mx+mbc,1-mbc:my+mbc)
    real(kind=8), intent(inout) :: aux(maux,1-mbc:mx+mbc,1-mbc:my+mbc)

    integer :: i, j
    real(kind=8) :: h, u, v, speed, bx, by, bxx, bxy, byy, kappa
    real(kind=8) :: mu, xi, C, a, b

    if (.not. friction_forcing) return

    do j = 1, my
        do i = 1, mx
            h = q(1,i,j)
            if (h <= dry_tolerance) then
                q(2:3,i,j) = 0.d0
                cycle
            end if
            if (h > friction_depth) cycle

            u = q(2,i,j) / h
            v = q(3,i,j) / h
            speed = dsqrt(u**2 + v**2)
            if (speed == 0.d0) cycle

            call get_mu_xi(aux(1,i,j), mu, xi, C)

            bx = (aux(1,i+1,j) - aux(1,i-1,j)) / (2.d0*dx)
            by = (aux(1,i,j+1) - aux(1,i,j-1)) / (2.d0*dy)
            kappa = 0.d0
            if (curvature_correction_rh) then
                bxx = (aux(1,i+1,j) - 2.d0*aux(1,i,j) + aux(1,i-1,j)) / dx**2
                byy = (aux(1,i,j+1) - 2.d0*aux(1,i,j) + aux(1,i,j-1)) / dy**2
                bxy = (aux(1,i+1,j+1) - aux(1,i+1,j-1) - aux(1,i-1,j+1) &
                       + aux(1,i-1,j-1)) / (4.d0*dx*dy)
                kappa = (u*u*bxx + 2.d0*u*v*bxy + v*v*byy) / speed**2
            end if

            call drag_coefficients(h, u, v, bx, by, kappa, mu, xi, g, a, b)
            q(2:3,i,j) = q(2:3,i,j) * speed_after(speed, dt, a, b) / speed
        end do
    end do

end subroutine src2
