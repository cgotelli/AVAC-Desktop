! b4step2.f90 for AVAC 4: version = 4.5
! ============================================
subroutine b4step2(mbc, mx, my, meqn, q, xlower, ylower, dx, dy, t, dt, &
                   maux, aux, actualstep)
! ============================================
!
! Called before each call to step2 on a given AMR level.
!
! This local version extends the standard GeoClaw b4step2.f90 with:
!   1. Storage of dx, dy and dt in rheology_module for rpn2_geoclaw.f.
!   2. Slopes of the free surface (aux 2 and 3) and of the bed (aux 4 and 5)
!      along x and y, used by the friction in rpn2_geoclaw.f.

    use geoclaw_module, only: dry_tolerance
    use geoclaw_module, only: g => grav
    use geoclaw_module, only: speed_limit
    use topo_module, only: num_dtopo, topotime
    use topo_module, only: aux_finalized
    use topo_module, only: xlowdtopo, xhidtopo, ylowdtopo, yhidtopo

    use amr_module, only: xlowdomain => xlower
    use amr_module, only: ylowdomain => ylower
    use amr_module, only: xhidomain => xupper
    use amr_module, only: yhidomain => yupper
    use amr_module, only: xperdom, yperdom, spheredom, NEEDS_TO_BE_SET
    use amr_module, only: outunit

    use storm_module, only: set_storm_fields

    ! Store current grid spacings for the D-Claw static yield check in rpn2
    use rheology_module, only: dx_avac, dy_avac, dt_avac
    use amr_module, only: hxposs, possk, mxnest

    implicit none

    ! Subroutine arguments
    integer, intent(in) :: meqn
    integer, intent(inout) :: mbc, mx, my, maux
    real(kind=8), intent(inout) :: xlower, ylower, dx, dy, t, dt
    real(kind=8), intent(inout) :: q(meqn,1-mbc:mx+mbc,1-mbc:my+mbc)
    real(kind=8), intent(inout) :: aux(maux,1-mbc:mx+mbc,1-mbc:my+mbc)
    logical, intent(in) :: actualstep

    ! Local variables
    integer :: i, j, level
    real(kind=8) :: h, s, sratio, mu, xi, C, bx, by, eta_x, eta_y

    ! Store grid spacings for use in rpn2_geoclaw.f (D-Claw yield check)
    dx_avac = dx
    dy_avac = dy

    ! Check for NaNs in the solution
    call check4nans(meqn, mbc, mx, my, q, t, 1)

    ! Check for h < 0 and reset to zero
    ! check for h <= drytolerance (same definition of a dry cell as in rpn2)
    ! set hu = hv = 0 in all these cells
    forall(i=1-mbc:mx+mbc, j=1-mbc:my+mbc, q(1,i,j) <= dry_tolerance)
        q(1,i,j) = max(q(1,i,j), 0.d0)
        q(2:3,i,j) = 0.d0
    end forall

    ! Check for fluid speed sqrt(u**2 + v**2) > speed_limit
    ! and reset by scaling (u,v) down to this value (preserving direction)
    do j = 1-mbc, my+mbc
        do i = 1-mbc, mx+mbc
            if (q(1,i,j) > 0.d0) then
                s = sqrt((q(2,i,j)**2 + q(3,i,j)**2)) / q(1,i,j)
                if (s > speed_limit) then
                    sratio = speed_limit / s
                    q(2,i,j) = q(2,i,j) * sratio
                    q(3,i,j) = q(3,i,j) * sratio
                endif
            endif
        enddo
    enddo

    if (aux_finalized < 2 .and. actualstep) then
        aux(1,:,:) = NEEDS_TO_BE_SET
        call setaux(mbc, mx, my, xlower, ylower, dx, dy, maux, aux)
    endif

    if (actualstep) then
        call set_storm_fields(maux, mbc, mx, my, xlower, ylower, dx, dy, t, aux)
    end if

    do level = 1, mxnest
        if (abs(hxposs(level)-dx) < 1.d-6*dx) dt_avac = possk(level)
    end do
    aux(2:5,:,:) = 0.d0
    do j = 2-mbc, my+mbc-1
        do i = 2-mbc, mx+mbc-1
            aux(4,i,j) = (aux(1,i+1,j) - aux(1,i-1,j)) / (2.d0*dx)
            aux(5,i,j) = (aux(1,i,j+1) - aux(1,i,j-1)) / (2.d0*dy)
            if (q(1,i,j) <= dry_tolerance) cycle
            aux(2,i,j) = aux(4,i,j) + (q(1,i+1,j) - q(1,i-1,j)) / (2.d0*dx)
            aux(3,i,j) = aux(5,i,j) + (q(1,i,j+1) - q(1,i,j-1)) / (2.d0*dy)
        end do
    end do

end subroutine b4step2
