"""Nutrition formulas of VitaCalc.

The formulas, constants and input ranges come from the calculation engine of
my graduation project VitaCore. The source of each constant is written next
to it.
"""

from __future__ import annotations

import math
from enum import Enum


class Sex(str, Enum):
    MALE = "male"
    FEMALE = "female"


class Activity(str, Enum):
    SEDENTARY = "sedentary"
    LIGHT = "light"
    MODERATE = "moderate"
    ACTIVE = "active"
    VIGOROUS = "vigorous"


class Goal(str, Enum):
    LOSE_FAT = "lose_fat"
    MAINTAIN = "maintain"
    GAIN_MUSCLE = "gain_muscle"


# Supported input ranges, the same as in VitaCore. Values outside these ranges
# are rejected instead of being silently extrapolated.
AGE_RANGE = (18, 80)
HEIGHT_CM_RANGE = (130.0, 230.0)
WEIGHT_KG_RANGE = (35.0, 250.0)
# Daily energy targets accepted by /macros (design parameter): 1200 kcal is the
# lowest intake VitaCore prescribes, 8500 kcal is above every target it can
# produce for the ranges above.
TARGET_KCAL_RANGE = (1200, 8500)

SOURCE_BMI = "WHO, Obesity: preventing and managing the global epidemic, 2000"
SOURCE_REE = "Mifflin et al., Am J Clin Nutr 1990;51(2):241-247"
SOURCE_PAL = "FAO/WHO/UNU, Human energy requirements, FAO 2004"
SOURCE_AMDR = "Institute of Medicine, Dietary Reference Intakes, 2005"

# Adult BMI classes: (upper limit in kg/m2, class). [WHO 2000]
BMI_CLASSES = (
    (18.5, "underweight"),
    (25.0, "normal"),
    (30.0, "pre_obese"),
    (35.0, "obese_class_1"),
    (40.0, "obese_class_2"),
)
BMI_TOP_CLASS = "obese_class_3"

# Physical activity level (PAL) multipliers. [FAO 2004]
PAL = {
    Activity.SEDENTARY: 1.45,
    Activity.LIGHT: 1.60,
    Activity.MODERATE: 1.75,
    Activity.ACTIVE: 1.90,
    Activity.VIGOROUS: 2.05,
}

# Atwater general factors, kcal per gram.
KCAL_PER_G_PROTEIN = 4.0
KCAL_PER_G_CARBOHYDRATE = 4.0
KCAL_PER_G_FAT = 9.0

# Daily protein per kg of body weight (ISSN position stand, 1.4-2.0 g/kg).
PROTEIN_G_PER_KG = {Goal.LOSE_FAT: 2.0, Goal.MAINTAIN: 1.6, Goal.GAIN_MUSCLE: 1.6}

# Acceptable Macronutrient Distribution Ranges, as shares of energy. [IOM 2005]
AMDR_PROTEIN = (0.10, 0.35)
AMDR_FAT_MIN = 0.20
AMDR_CARBOHYDRATE_MIN = 0.45
# Share of energy given to fat unless carbohydrate would fall below its minimum.
DEFAULT_FAT_SHARE = 0.30


def round_half_up(value: float) -> int:
    """Round to the nearest whole number; halves go up (2.5 becomes 3)."""

    return int(math.floor(value + 0.5 + 1e-9))


def body_mass_index(weight_kg: float, height_cm: float) -> float:
    """Body mass index in kg/m2."""

    height_m = height_cm / 100.0
    return weight_kg / (height_m * height_m)


def classify_bmi(bmi: float) -> str:
    """WHO class of an adult body mass index."""

    for upper_limit, name in BMI_CLASSES:
        if bmi < upper_limit:
            return name
    return BMI_TOP_CLASS


def resting_energy(sex: Sex, weight_kg: float, height_cm: float, age: int) -> float:
    """Resting energy expenditure in kcal per day (Mifflin-St Jeor).

    REE = 10 x weight (kg) + 6.25 x height (cm) - 5 x age (years) + s,
    where s is +5 for men and -161 for women.
    """

    sex_term = 5.0 if sex is Sex.MALE else -161.0
    return 10.0 * weight_kg + 6.25 * height_cm - 5.0 * age + sex_term


def daily_energy(resting_kcal: float, activity: Activity) -> float:
    """Total daily energy expenditure: resting energy times the PAL factor."""

    return resting_kcal * PAL[activity]


def macro_targets(target_kcal: int, weight_kg: float, goal: Goal) -> dict:
    """Split a daily energy target into protein, fat and carbohydrate grams.

    1. Protein is set per kg of body weight, then kept inside its AMDR.
    2. Fat gets 30% of energy, lowered as far as 20% when carbohydrate would
       otherwise fall below 45%.
    3. Carbohydrate gets the remaining energy.
    """

    wanted_protein_kcal = PROTEIN_G_PER_KG[goal] * weight_kg * KCAL_PER_G_PROTEIN
    low, high = AMDR_PROTEIN
    protein_kcal = min(max(wanted_protein_kcal, low * target_kcal), high * target_kcal)
    protein_share = protein_kcal / target_kcal

    fat_share = min(
        DEFAULT_FAT_SHARE,
        max(AMDR_FAT_MIN, 1.0 - protein_share - AMDR_CARBOHYDRATE_MIN),
    )
    fat_kcal = fat_share * target_kcal
    carbohydrate_kcal = target_kcal - protein_kcal - fat_kcal

    protein_g = round_half_up(protein_kcal / KCAL_PER_G_PROTEIN)
    fat_g = round_half_up(fat_kcal / KCAL_PER_G_FAT)
    carbohydrate_g = round_half_up(carbohydrate_kcal / KCAL_PER_G_CARBOHYDRATE)

    energy_kcal = (
        protein_g * KCAL_PER_G_PROTEIN
        + fat_g * KCAL_PER_G_FAT
        + carbohydrate_g * KCAL_PER_G_CARBOHYDRATE
    )

    return {
        "protein_g": protein_g,
        "fat_g": fat_g,
        "carbohydrate_g": carbohydrate_g,
        "energy_kcal": int(energy_kcal),
        "protein_g_per_kg": round(protein_g / weight_kg, 2),
        "protein_limited_by_amdr": protein_kcal != wanted_protein_kcal,
        "source": SOURCE_AMDR,
    }
