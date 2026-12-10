! Isolate the occupancy guard using a counted Riemann callback. Full numerical
! equivalence with the real Riemann solver is tested by the audit matrix.
module amr_module
    logical :: use_fwaves=.true.
    integer :: mwaves=3, method(7)=[0,1,0,0,0,0,0], mthlim(3)=0
end module
module geoclaw_module
    integer :: coordinate_system=1
    real(kind=8) :: earth_radius=6371000.d0, deg2rad=.0174532925199433d0
end module
module rheology_module
    logical :: use_fwave_positivity_limiter=.false.
end module
module callback_count
    integer :: calls=0
end module

program guard_test
    use callback_count
    implicit none
    integer, parameter :: meqn=4,maux=5,mbc=3,mx=4,maxm=4
    real(kind=8) :: q(meqn,1-mbc:maxm+mbc),aux(maux,1-mbc:maxm+mbc)
    real(kind=8) :: dtdx(1-mbc:maxm+mbc),fm(meqn,1-mbc:maxm+mbc),fp(meqn,1-mbc:maxm+mbc)
    real(kind=8) :: gm(meqn,1-mbc:maxm+mbc,2),gp(meqn,1-mbc:maxm+mbc,2),cfl
    integer :: direction,scenario
    external :: counted_rpn,unused_rpt
    aux=0.d0
    dtdx=.25d0
    do direction=1,2
        do scenario=1,6
            q=0.d0
            calls=0
            select case(scenario)
            case(2)
                q(1,1-mbc)=1.d0 ! Wet outermost ghost cell.
            case(3)
                q(2,mx+mbc)=1.d0 ! Residual ghost momentum, zero depth.
            case(4)
                q(1,2)=1.d-300 ! Positive depth, however small, is not zero.
            case(5)
                q(4,2)=1.d0 ! All state components must be checked.
            case(6)
                q(3,2)=1.d0 ! Interior momentum at zero depth.
            end select
            fm=-99.d0
            fp=-99.d0
            gm=-99.d0
            gp=-99.d0
            cfl=-99.d0
            call flux2(direction,maxm,meqn,maux,mbc,mx,q,dtdx,aux,aux,aux, &
                       fm,fp,gm,gp,cfl,counted_rpn,unused_rpt)
            if (scenario==1) then
                if (calls/=0 .or. cfl/=0.d0) error stop 'Empty slice was not safely skipped'
            else
                if (calls/=1 .or. cfl/=.125d0) error stop 'Nonzero state was incorrectly skipped'
            endif
            if (any(fm/=0.d0).or.any(fp/=0.d0).or.any(gm/=0.d0).or.any(gp/=0.d0)) &
                error stop 'Flux outputs not cleared'
        enddo
    enddo
    print *, 'PASS: 12 directional occupancy/ghost/CFL cases'
end program

subroutine counted_rpn(ixy,maxm,meqn,mwaves,maux,mbc,mx,ql,qr,auxl,auxr,fwave,s,amdq,apdq)
    use callback_count
    implicit none
    integer :: ixy,maxm,meqn,mwaves,maux,mbc,mx
    real(kind=8) :: ql(meqn,1-mbc:maxm+mbc),qr(meqn,1-mbc:maxm+mbc)
    real(kind=8) :: auxl(maux,1-mbc:maxm+mbc),auxr(maux,1-mbc:maxm+mbc)
    real(kind=8) :: fwave(meqn,mwaves,1-mbc:maxm+mbc),s(mwaves,1-mbc:maxm+mbc)
    real(kind=8) :: amdq(meqn,1-mbc:maxm+mbc),apdq(meqn,1-mbc:maxm+mbc)
    calls=calls+1
    fwave=0.d0
    amdq=0.d0
    apdq=0.d0
    s=.5d0
end subroutine
subroutine unused_rpt()
    error stop 'Unexpected transverse callback in first-order fixture'
end subroutine
subroutine limiter()
    error stop 'Unexpected limiter in first-order fixture'
end subroutine
subroutine limiter_range()
    error stop 'Unexpected range limiter in first-order fixture'
end subroutine
