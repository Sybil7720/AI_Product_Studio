CURRENT_PRODUCT = None


def set_product(name):
    global CURRENT_PRODUCT
    CURRENT_PRODUCT = name


def get_product():

    if CURRENT_PRODUCT is None:
        return "bmw_gear_shift_cover"

    return CURRENT_PRODUCT