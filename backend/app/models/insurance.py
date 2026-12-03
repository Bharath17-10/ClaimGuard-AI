from enum import Enum


class InsuranceType(str, Enum):
    HEALTH = "health"
    BIKE = "bike"
    CAR = "car"
    HOME = "home"
    LIFE = "life"
    TRAVEL = "travel"
    SHOP = "shop"
    FAMILY = "family"
    OTHER = "other"
