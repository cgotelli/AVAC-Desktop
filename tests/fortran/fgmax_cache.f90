module amr_module
    integer :: mxnest=1, iregridcount(2)=0
end module
module fgmax_module
    integer :: FG_NUM_VAL=2
    type fgrid
        integer :: npts=3, interp_method=1
        real(kind=8), allocatable :: x(:),y(:)
    end type
end module
