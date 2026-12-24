"""Unit tests of the formulas: no web server involved."""

from app import calc


def test_round_half_up_rounds_halves_up():
    assert calc.round_half_up(2.5) == 3
    assert calc.round_half_up(325.5) == 326
    assert calc.round_half_up(2.4) == 2


def test_body_mass_index():
    # 70 kg / (1.75 m)^2 = 22.857...
    assert round(calc.body_mass_index(70, 175), 2) == 22.86


def test_bmi_classes_change_exactly_at_the_who_cut_offs():
    assert calc.classify_bmi(18.4) == "underweight"
    assert calc.classify_bmi(18.5) == "normal"
    assert calc.classify_bmi(24.9) == "normal"
    assert calc.classify_bmi(25.0) == "pre_obese"
    assert calc.classify_bmi(30.0) == "obese_class_1"
    assert calc.classify_bmi(35.0) == "obese_class_2"
    assert calc.classify_bmi(40.0) == "obese_class_3"


def test_resting_energy_mifflin_st_jeor():
    # Man: 10*70 + 6.25*175 - 5*25 + 5 = 1673.75
    assert calc.resting_energy(calc.Sex.MALE, 70, 175, 25) == 1673.75
    # Woman: 10*60 + 6.25*165 - 5*30 - 161 = 1320.25
    assert calc.resting_energy(calc.Sex.FEMALE, 60, 165, 30) == 1320.25


def test_daily_energy_multiplies_by_the_activity_factor():
    assert calc.daily_energy(2000, calc.Activity.SEDENTARY) == 2900
    assert calc.daily_energy(2000, calc.Activity.VIGOROUS) == 4100


def test_macros_for_maintenance():
    # Protein 1.6 g/kg * 70 kg = 112 g (448 kcal); fat 30% = 750 kcal = 83 g;
    # carbohydrate gets the rest: 1302 kcal = 325.5 g, rounded up to 326 g.
    result = calc.macro_targets(2500, 70, calc.Goal.MAINTAIN)
    assert result["protein_g"] == 112
    assert result["fat_g"] == 83
    assert result["carbohydrate_g"] == 326
    assert result["energy_kcal"] == 2499
    assert result["protein_limited_by_amdr"] is False


def test_macros_keep_protein_inside_its_amdr():
    # 2.0 g/kg * 120 kg would be 960 kcal, more than 35% of 1500 kcal (525).
    # Protein is capped at 525 kcal, fat drops to 20%, carbohydrate stays at 45%.
    result = calc.macro_targets(1500, 120, calc.Goal.LOSE_FAT)
    assert result["protein_g"] == 131
    assert result["fat_g"] == 33
    assert result["carbohydrate_g"] == 169
    assert result["protein_limited_by_amdr"] is True
