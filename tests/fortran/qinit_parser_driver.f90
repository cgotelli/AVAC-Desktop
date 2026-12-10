program parser_test
    use qinit_module
    implicit none
    character(len=150) :: filename
    integer :: unit,status,output
    real(kind=8) :: x,y,value
    call get_command_argument(1,filename)
    call read_qinit(filename)
    open(newunit=output,file='parsed.bin',status='replace',form='unformatted',access='stream')
    write(output) x_low_qinit,y_low_qinit,x_hi_qinit,y_hi_qinit,dx_qinit,dy_qinit
    open(newunit=unit,file=trim(filename),status='old',action='read')
    do
        call read_xyz_record(unit,x,y,value,status)
        if (status<0) exit
        if (status>0) error stop 'Malformed XYZ record'
        write(output) x,y,value
    enddo
    close(unit)
    close(output)
end program
