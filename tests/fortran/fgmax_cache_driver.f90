program cache_test
    use iso_fortran_env, only: int64
    use omp_lib
    use amr_module
    use fgmax_module
    use fgmax_cache_module
    implicit none
    type(fgrid) :: fg
    integer :: k(3)=[1,2,3],index,thread
    integer, pointer :: i(:),j(:)
    real(kind=8), pointer :: weights(:,:)
    real(kind=8), pointer, contiguous :: values(:,:,:),samples(:,:)
    integer(int64) :: hits,misses,bytes
    logical :: mapped
    allocate(fg%x(3),fg%y(3))
    fg%x=[.5d0,1.d0,1.5d0]
    fg%y=[.5d0,.5d0,1.5d0]
    call avac_fgmax_cache_reset()
    call mapping()
    if (.not.mapped.or.any(i/=[1,1,2]).or.any(j/=[1,1,2])) error stop 'Cell indices'
    if (any(weights(:,2)/=[.5d0,.5d0,0.d0,0.d0])) error stop 'Bilinear weights'
    call mapping()
    call avac_fgmax_cache_stats(hits,misses,bytes)
    if (hits/=1.or.misses/=1) error stop 'Mapping was not reused'
    fg%x(2)=1.25d0
    call mapping()
    if (any(weights(:,2)/=[.25d0,.75d0,0.d0,0.d0])) error stop 'Stale point definition'
    k=[3,2,1]
    call mapping()
    if (any(i/=[2,1,1])) error stop 'Stale point ordering/mask'
    fg%interp_method=0
    call mapping()
    if (any(weights/=0.d0)) error stop 'Stale interpolation method'
    iregridcount(1)=1
    call mapping()
    call avac_fgmax_cache_stats(hits,misses,bytes)
    if (bytes/=180) error stop 'Regridding did not invalidate mappings'
    do index=1,20
        fg%x(2)=1.d0+.01d0*index
        call mapping()
    enddo
    call avac_fgmax_cache_stats(hits,misses,bytes)
    if (bytes>8*180) error stop 'LRU slot bound exceeded'
    call avac_fgmax_scratch(8,4,2,values)
    values=7.d0
    call avac_fgmax_scratch(3,2,1,values)
    if (any(shape(values)/=[2,5,4]).or.any(lbound(values)/=[1,0,0])) error stop 'Scratch shape'
    values=-3.d0
    call avac_fgmax_sample_scratch(11,samples)
    samples=5.d0
    if (any(values/=-3.d0)) error stop 'Scratch arrays alias one another'

!$omp parallel num_threads(4) private(thread,values,samples,i,j,weights,mapped,hits,misses,bytes)
    thread=omp_get_thread_num()
    call avac_fgmax_cache_reset()
    call avac_fgmax_scratch(8+thread,4,2,values)
    values=real(thread,kind=8)
    call avac_fgmax_sample_scratch(12+thread,samples)
    samples=real(thread+10,kind=8)
    call avac_fgmax_mapping(fg,1,1,4,4,2,1.d0,1.d0,0.d0,0.d0,k,3,mapped,i,j,weights)
    call avac_fgmax_mapping(fg,1,1,4,4,2,1.d0,1.d0,0.d0,0.d0,k,3,mapped,i,j,weights)
!$omp barrier
    if (any(values/=real(thread,kind=8))) error stop 'Shared value scratch across threads'
    if (any(samples/=real(thread+10,kind=8))) error stop 'Shared sample scratch across threads'
    call avac_fgmax_cache_stats(hits,misses,bytes)
    if (hits/=1.or.misses/=1.or.bytes/=180) error stop 'Shared mapping state across threads'
    call avac_fgmax_cache_reset()
    call avac_fgmax_cache_stats(hits,misses,bytes)
    if (bytes/=0) error stop 'Cache reset leaked storage'
!$omp end parallel
    print *, 'PASS: mappings, invalidation, bounds, buffer shapes and four-thread isolation'
contains
    subroutine mapping()
        call avac_fgmax_mapping(fg,1,1,4,4,2,1.d0,1.d0,0.d0,0.d0,k,3,mapped,i,j,weights)
    end subroutine
end program
