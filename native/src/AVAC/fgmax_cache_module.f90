! AVAC-only diagnostic work reuse. No state or diagnostic values are cached.
module fgmax_cache_module
    use iso_fortran_env, only: int64
    use amr_module, only: mxnest, iregridcount
    use fgmax_module, only: fgrid, FG_NUM_VAL
    implicit none
    private
    public :: avac_fgmax_scratch, avac_fgmax_sample_scratch, avac_fgmax_mapping
    public :: avac_fgmax_cache_reset, avac_fgmax_cache_stats

    integer, parameter :: slots=8
    integer(int64), parameter :: total_map_budget=64_int64*1024*1024
    type mapping_entry
        logical :: valid=.false.
        integer :: key(8)=0
        real(kind=8) :: geometry(4)=0.d0
        integer(int64) :: stamp=0, bytes=0
        integer, pointer :: k(:)=>null(), i(:)=>null(), j(:)=>null()
        real(kind=8), pointer :: x(:)=>null(), y(:)=>null(), weights(:,:)=>null()
    end type
    type(mapping_entry), target, save :: entries(slots)
    real(kind=8), allocatable, target, save :: value_buffer(:), sample_buffer(:)
    integer(int64), save :: generation=-1, clock=0, hits=0, misses=0, used_bytes=0
!$omp threadprivate(entries, value_buffer, sample_buffer, generation, clock, hits, misses, used_bytes)

contains

    subroutine avac_fgmax_scratch(mx,my,mbc,values)
        integer, intent(in) :: mx,my,mbc
        real(kind=8), pointer, contiguous, intent(out) :: values(:,:,:)
        integer :: required
        required=FG_NUM_VAL*(mx+2*mbc)*(my+2*mbc)
        if (allocated(value_buffer)) then
            if (size(value_buffer)<required) deallocate(value_buffer)
        endif
        if (.not. allocated(value_buffer)) allocate(value_buffer(required))
        ! Remap a contiguous prefix: passing a sliced oversized 3-D buffer
        ! would otherwise introduce hidden copy-in/copy-out temporaries.
        values(1:FG_NUM_VAL,1-mbc:mx+mbc,1-mbc:my+mbc)=>value_buffer(1:required)
    end subroutine

    subroutine avac_fgmax_sample_scratch(n,values)
        integer, intent(in) :: n
        real(kind=8), pointer, contiguous, intent(out) :: values(:,:)
        integer :: required
        required=FG_NUM_VAL*n
        if (allocated(sample_buffer)) then
            if (size(sample_buffer)<required) deallocate(sample_buffer)
        endif
        if (.not. allocated(sample_buffer)) allocate(sample_buffer(required))
        values(1:FG_NUM_VAL,1:n)=>sample_buffer(1:required)
    end subroutine

    subroutine discard(entry)
        type(mapping_entry), intent(inout) :: entry
        if (associated(entry%k)) then
            deallocate(entry%k,entry%i,entry%j,entry%x,entry%y,entry%weights)
        endif
        used_bytes=used_bytes-entry%bytes
        entry%bytes=0
        entry%valid=.false.
    end subroutine

    subroutine avac_fgmax_cache_reset()
        integer :: index
        do index=1,slots
            call discard(entries(index))
        enddo
        generation=-1
        clock=0
        hits=0
        misses=0
        if (allocated(value_buffer)) deallocate(value_buffer)
        if (allocated(sample_buffer)) deallocate(sample_buffer)
    end subroutine

    subroutine avac_fgmax_cache_stats(hit_count,miss_count,bytes)
        integer(int64), intent(out) :: hit_count,miss_count,bytes
        hit_count=hits
        miss_count=misses
        bytes=used_bytes
    end subroutine

    subroutine avac_fgmax_mapping(fg,ifg,level,mx,my,mbc,dx,dy,xlower,ylower,klist,n, &
                                  mapped,cell_i,cell_j,weights)
        type(fgrid), intent(in) :: fg
        integer, intent(in) :: ifg,level,mx,my,mbc,n,klist(n)
        real(kind=8), intent(in) :: dx,dy,xlower,ylower
        logical, intent(out) :: mapped
        integer, pointer, intent(out) :: cell_i(:),cell_j(:)
        real(kind=8), pointer, intent(out) :: weights(:,:)
        type(mapping_entry), pointer :: entry
        integer :: key(8),index,chosen,oldest,point,k,threads,omp_get_max_threads
        integer(int64) :: current_generation,budget,required,oldest_stamp
        real(kind=8) :: geometry(4),x,y,ax,ay
        logical :: same

        mapped=.false.
        nullify(cell_i,cell_j,weights)
! Mapping reuse is experimental: measured worker-local cache churn costs more
! than recomputing indices. Production retains scratch reuse only. The opt-in
! flag keeps the independently validated experiment reproducible.
#if !defined(AVAC_FGMAX_MAPPING) || defined(AVAC_FGMAX_NO_MAPPING)
        return
#endif
        if (n<=0) return
        threads=1
!$      threads=omp_get_max_threads()
        budget=total_map_budget/max(1,threads)
        ! Three integer indices, two coordinates, four weights per point.
        required=int(n,int64)*(3*4+6*8)
        if (required>budget) return
        current_generation=sum(int(iregridcount(1:mxnest),int64))
        if (current_generation/=generation) then
            do index=1,slots
                call discard(entries(index))
            enddo
            generation=current_generation
        endif
        key=[ifg,level,mx,my,mbc,fg%npts,fg%interp_method,n]
        geometry=[dx,dy,xlower,ylower]
        clock=clock+1
        chosen=0
        do index=1,slots
            entry=>entries(index)
            if (.not. entry%valid) cycle
            if (any(entry%key/=key).or.any(entry%geometry/=geometry)) cycle
            same=.true.
            ! Verify actual selected point identities and coordinates, not
            ! just dimensions or pointer addresses. This detects definition
            ! and mask changes even if an identifier or allocation is reused.
            do point=1,n
                k=klist(point)
                if (entry%k(point)/=k) then
                    same=.false.
                    exit
                endif
                if (entry%x(point)/=fg%x(k).or.entry%y(point)/=fg%y(k)) then
                    same=.false.
                    exit
                endif
            enddo
            if (same) then
                entry%stamp=clock
                hits=hits+1
                cell_i=>entry%i
                cell_j=>entry%j
                weights=>entry%weights
                mapped=.true.
                return
            endif
        enddo
        misses=misses+1
        ! Evict least recently used entries until both a slot and budget are
        ! available. All entries belong to this worker; no shared pointers or
        ! locks survive the return from the interpolation call.
        do
            chosen=0
            oldest=0
            oldest_stamp=huge(oldest_stamp)
            do index=1,slots
                if (.not. entries(index)%valid) then
                    chosen=index
                else if (entries(index)%stamp<oldest_stamp) then
                    oldest_stamp=entries(index)%stamp
                    oldest=index
                endif
            enddo
            if (chosen>0.and.used_bytes+required<=budget) exit
            if (oldest==0) return
            call discard(entries(oldest))
        enddo
        entry=>entries(chosen)
        allocate(entry%k(n),entry%i(n),entry%j(n),entry%x(n),entry%y(n),entry%weights(4,n))
        entry%key=key
        entry%geometry=geometry
        entry%stamp=clock
        entry%bytes=required
        used_bytes=used_bytes+required
        entry%k=klist
        entry%weights=0.d0
        do point=1,n
            k=klist(point)
            entry%x(point)=fg%x(k)
            entry%y(point)=fg%y(k)
            if (fg%interp_method==0) then
                entry%i(point)=int((fg%x(k)-xlower+dx)/dx)
                entry%j(point)=int((fg%y(k)-ylower+dy)/dy)
            else
                entry%i(point)=nint((fg%x(k)-xlower)/dx)
                entry%j(point)=nint((fg%y(k)-ylower)/dy)
            endif
            if (fg%interp_method==1) then
                ! Keep the original sequence and expressions exactly.
                x=xlower+(entry%i(point)-0.5d0)*dx
                ax=(fg%x(k)-x)/dx
                y=ylower+(entry%j(point)-0.5d0)*dy
                ay=(fg%y(k)-y)/dy
                entry%weights(1,point)=(1.d0-ax)*(1.d0-ay)
                entry%weights(2,point)=ax*(1.d0-ay)
                entry%weights(3,point)=(1.d0-ax)*ay
                entry%weights(4,point)=ax*ay
            endif
        enddo
        entry%valid=.true.
        cell_i=>entry%i
        cell_j=>entry%j
        weights=>entry%weights
        mapped=.true.
    end subroutine
end module fgmax_cache_module
