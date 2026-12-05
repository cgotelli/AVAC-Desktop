! setprob.f90 for AVAC 4: version = 4.5
subroutine setprob

    ! Reads setprob.data, written by setrun.py, and fills rheology_module.
    ! The order of the reads must match the calls to add_param in setrun.py.

    use rheology_module
    use amr_module, only: nghost

    implicit none

    character(len=12) :: fname, free_surface
    character(len=20) :: constitutive_model
    integer :: k, itype_init
    real(kind=8) :: d_0, x_b, theta
    common /initial_conditions/ free_surface     ! read by qinit.f90
    common /initial_depth/ d_0, theta, x_b       ! read by qinit.f90

    fname = 'setprob.data'
    call opendatafile(7, fname)

    read(7,*) rho_rh
    read(7,*) n_zones_rh
    allocate(z_breaks_rh(max(n_zones_rh-1,1)), mu_zones_rh(n_zones_rh), &
             xi_zones_rh(n_zones_rh), C_zones_rh(n_zones_rh))
    do k = 1, n_zones_rh - 1
        read(7,*) z_breaks_rh(k)
    end do
    do k = 1, n_zones_rh
        read(7,*) mu_zones_rh(k)
    end do
    do k = 1, n_zones_rh
        read(7,*) xi_zones_rh(k)
    end do
    do k = 1, n_zones_rh
        read(7,*) C_zones_rh(k)
    end do
    read(7,*) slope_correction_rh
    read(7,*) curvature_correction_rh
    read(7,*) static_increase_rh
    read(7,*) constitutive_model
    read(7,*) itype_init
    if (itype_init == 0) then       ! synthetic topography only
        read(7,*) theta
        read(7,*) free_surface
        read(7,*) d_0
        read(7,*) x_b
    end if
    close(unit=7)

    select case (trim(constitutive_model))
    case ('Coulomb')
        imodel_rh = 1
    case ('Voellmy')
        imodel_rh = 2
    case ('cohesive_Voellmy')
        imodel_rh = 3
    case default
        print *, 'ERROR in setprob: unknown constitutive_model = ', trim(constitutive_model)
        print *, 'Valid options are: Coulomb, Voellmy, cohesive_Voellmy'
        stop
    end select

    ! The positivity limiter needs five ghost cells (see setrun.py)
    use_fwave_positivity_limiter = nghost >= 5

    print *, 'constitutive_model   = ', trim(constitutive_model)
    print *, 'rho (kg/m3)          = ', rho_rh
    print *, 'slope correction     = ', slope_correction_rh
    print *, 'curvature correction = ', curvature_correction_rh
    print *, 'static friction inc. = ', static_increase_rh
    do k = 1, n_zones_rh
        print *, 'zone', k, ': mu =', mu_zones_rh(k), ' xi =', xi_zones_rh(k), ' C =', C_zones_rh(k)
        if (k < n_zones_rh) print *, '  up to z =', z_breaks_rh(k), ' m'
    end do

end subroutine setprob
