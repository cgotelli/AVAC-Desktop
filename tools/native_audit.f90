! Validation-only instrumentation, linked by profile_avac.py --audit.
! It reads solver state without calling valout (which rounds tiny values).
subroutine avac_audit_snapshot(kind, selected_level, nvar, naux, time, dt, cfl_value)
    use iso_fortran_env, only: int32, real64
    use amr_module, only: alloc, node, rnode, lstart, lfine, nghost, &
        ndilo, ndihi, ndjlo, ndjhi, store1, storeaux, levelptr, timemult, &
        hxposs, hyposs, xlower, ylower, xupper, yupper, mxnest
    use fgmax_module, only: FG_num_fgrids, FG_fgrids, FG_NUM_VAL, FG_NUM_AUX, fgrid
    implicit none
    integer, intent(in) :: kind, selected_level, nvar, naux
    real(real64), intent(in) :: time, dt, cfl_value
    logical, save :: initialized = .false., enabled = .false.
    integer, save :: audit_unit
    integer :: level, first, last, p, npatches, nx, ny, mitot, qloc, aloc
    integer :: i, j, m, status, ifg
    type(fgrid), pointer :: fg
    character(len=16) :: option

    if (.not. initialized) then
        call get_environment_variable('AVAC_VALIDATION', option, status=status)
        enabled = status == 0 .and. trim(option) == '1'
        if (enabled) then
            open(newunit=audit_unit, file='validation.bin', status='replace', &
                 form='unformatted', access='stream', action='write')
            write(audit_unit) 'AVACAUD2'
        endif
        initialized = .true.
    endif
    if (.not. enabled) return
    first = 1
    last = lfine
    if (selected_level > 0) then
        first = selected_level
        last = selected_level
    endif
    npatches = 0
    do level = first, last
        p = lstart(level)
        do while (p /= 0)
            npatches = npatches + 1
            p = node(levelptr, p)
        enddo
    enddo
    write(audit_unit) int([kind, selected_level, nvar, naux, npatches, lfine], int32)
    write(audit_unit) time, dt, cfl_value, xlower, ylower, xupper, yupper
    write(audit_unit) hxposs(1:lfine), hyposs(1:lfine)
    do level = first, last
        p = lstart(level)
        do while (p /= 0)
            nx = node(ndihi,p) - node(ndilo,p) + 1
            ny = node(ndjhi,p) - node(ndjlo,p) + 1
            mitot = nx + 2*nghost
            qloc = node(store1,p)
            aloc = node(storeaux,p)
            write(audit_unit) int([level, node(ndilo,p), node(ndjlo,p), nx, ny], int32)
            write(audit_unit) rnode(timemult,p)
            write(audit_unit) (((alloc(qloc + m-1 + nvar*((i+nghost-1) + &
                mitot*(j+nghost-1))), m=1,nvar), i=1,nx), j=1,ny)
            if (naux > 0) then
                write(audit_unit) (((alloc(aloc + m-1 + naux*((i+nghost-1) + &
                    mitot*(j+nghost-1))), m=1,naux), i=1,nx), j=1,ny)
            endif
            p = node(levelptr,p)
        enddo
    enddo
    write(audit_unit) int(FG_num_fgrids,int32)
    do ifg = 1, FG_num_fgrids
        fg => FG_fgrids(ifg)
        write(audit_unit) int([fg%fgno, fg%npts, FG_NUM_VAL, FG_NUM_AUX, mxnest],int32)
        write(audit_unit) fg%x, fg%y, fg%valuemax, fg%tmax, fg%arrival_time, fg%aux, fg%t_last_updated
        write(audit_unit) int(fg%levelmax,int32)
    enddo
    flush(audit_unit)
end subroutine avac_audit_snapshot

subroutine avac_stage(label)
    use iso_fortran_env, only: int64, real64
    implicit none
    character(len=*), intent(in) :: label
    logical, save :: initialized = .false., enabled = .false.
    integer, save :: timing_unit
    integer(int64), save :: origin
    integer(int64) :: now, rate
    integer :: status
    character(len=16) :: option
    if (.not. initialized) then
        call get_environment_variable('AVAC_STAGE_TIMING', option, status=status)
        enabled = status == 0 .and. trim(option) == '1'
        if (enabled) then
            open(newunit=timing_unit, file='stages.tsv', status='replace', action='write')
            call system_clock(origin)
        endif
        initialized = .true.
    endif
    if (.not. enabled) return
    call system_clock(now, rate)
    write(timing_unit,'(ES25.17,A,A)') real(now-origin,real64)/real(rate,real64), achar(9), label
    flush(timing_unit)
end subroutine avac_stage

logical function avac_budget_enabled()
    implicit none
    integer :: status
    character(len=16) :: option
    call get_environment_variable('AVAC_BUDGET',option,status=status)
    avac_budget_enabled=status==0.and.trim(option)=='1'
end function

subroutine avac_budget_sum(q,nvar,nx,ny,mbc,dx,dy,total)
    implicit none
    integer, intent(in) :: nvar,nx,ny,mbc
    real(kind=8), intent(in) :: q(nvar,nx,ny),dx,dy
    real(kind=8), intent(out) :: total(3)
    integer :: i,j,m
    total=0.d0
    do j=mbc+1,ny-mbc
        do i=mbc+1,nx-mbc
            do m=1,3
                total(m)=total(m)+q(m,i,j)*dx*dy
            enddo
        enddo
    enddo
end subroutine

subroutine avac_budget_write(totals,patch,time,dt,dx,dy,nvar,nx,ny,mbc,fm,fp,gm,gp)
    use iso_fortran_env, only: int32
    use amr_module, only: node,nestlevel,ndilo,ndihi,ndjlo,ndjhi,mcapa,xlower,ylower,xupper,yupper
    implicit none
    integer, intent(in) :: patch,nvar,nx,ny,mbc
    real(kind=8), intent(in) :: totals(3,4),time,dt,dx,dy
    real(kind=8), intent(in) :: fm(nvar,nx,ny),fp(nvar,nx,ny),gm(nvar,nx,ny),gp(nvar,nx,ny)
    real(kind=8) :: flux(3),boundary(3)
    integer :: i,j,m
    integer, save :: unit
    logical, save :: opened=.false.
    if(mcapa/=0) error stop 'Budget audit currently requires Cartesian cells'
    flux=0.d0
    boundary=0.d0
    do j=mbc+1,ny-mbc
        do i=mbc+1,nx-mbc
            do m=1,3
                flux(m)=flux(m)-(dt/dx*(fm(m,i+1,j)-fp(m,i,j)) &
                              +dt/dy*(gm(m,i,j+1)-gp(m,i,j)))*dx*dy
            enddo
        enddo
    enddo
    do m=1,3
        if(node(ndilo,patch)==0) boundary(m)=boundary(m)+dt*dy*sum(fp(m,mbc+1,mbc+1:ny-mbc))
        if(node(ndihi,patch)==nint((xupper-xlower)/dx)-1) &
            boundary(m)=boundary(m)-dt*dy*sum(fm(m,nx-mbc+1,mbc+1:ny-mbc))
        if(node(ndjlo,patch)==0) boundary(m)=boundary(m)+dt*dx*sum(gp(m,mbc+1:nx-mbc,mbc+1))
        if(node(ndjhi,patch)==nint((yupper-ylower)/dy)-1) &
            boundary(m)=boundary(m)-dt*dx*sum(gm(m,mbc+1:nx-mbc,ny-mbc+1))
    enddo
!$omp critical(avac_budget_output)
    if(.not.opened) then
        open(newunit=unit,file='budget.bin',status='replace',access='stream',form='unformatted')
        write(unit) 'AVACBUD1'
        opened=.true.
    endif
    write(unit) int([node(nestlevel,patch),node(ndilo,patch),node(ndjlo,patch),nx-2*mbc,ny-2*mbc],int32)
    write(unit) time,dt,dx,dy,totals,flux,boundary
    flush(unit)
!$omp end critical(avac_budget_output)
end subroutine
