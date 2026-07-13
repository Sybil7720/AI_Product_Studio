import os


CURRENT_PRODUCT = None


def set_product(name):

    global CURRENT_PRODUCT
    CURRENT_PRODUCT = name

    os.environ["AI_PRODUCT"] = name



def get_product():

    if CURRENT_PRODUCT:
        return CURRENT_PRODUCT


    env_product = os.environ.get(
        "AI_PRODUCT"
    )

    if env_product:
        return env_product


    return "bmw_gear_shift_cover"

if __name__ == "__main__":
    main()