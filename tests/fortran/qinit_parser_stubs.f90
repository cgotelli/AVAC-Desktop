module amr_module
    real(kind=8) :: rinfinity=1.d99
    integer :: mcapa=0
end module
module geoclaw_module
    integer :: GEO_PARM_UNIT=6,coordinate_system=1
    real(kind=8) :: sea_level=-9999.d0
end module
module utility_module
contains
    subroutine parse_values(line,n,values)
        character(len=*) :: line
        integer :: n
        real(kind=8) :: values(16)
        error stop 'Unused mask parser in XYZ fixture'
    end subroutine
end module
subroutine opendatafile(unit,name)
    integer :: unit
    character(len=*) :: name
    error stop 'Unused settings reader in XYZ fixture'
end subroutine
