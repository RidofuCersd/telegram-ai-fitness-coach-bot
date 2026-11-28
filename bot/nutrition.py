"""Nutrition & body metrics calculator (BMI, BMR, TDEE via Mifflin-St Jeor)."""

from __future__ import annotations

from dataclasses import dataclass

from bot.database import UserProfile


@dataclass(frozen=True)
class NutritionSummary:
    """Calculated nutrition targets for a user."""

    bmi: float
    bmi_key: str
    bmr: int
    tdee: int
    target_kcal: int
    protein_g: int
    carbs_g: int
    fat_g: int


ACTIVITY_MULTIPLIERS: dict[int, float] = {
    3: 1.375,
    4: 1.55,
    5: 1.65,
}


def calculate_nutrition(profile: UserProfile) -> NutritionSummary:
    """Compute BMI, BMR, TDEE, and daily macro targets using Mifflin-St Jeor."""
    height_m = profile.height_cm / 100.0
    bmi = round(profile.weight_kg / (height_m * height_m), 1)

    if bmi < 18.5:
        bmi_key = "labels.bmi_under"
    elif bmi < 25.0:
        bmi_key = "labels.bmi_normal"
    elif bmi < 30.0:
        bmi_key = "labels.bmi_over"
    else:
        bmi_key = "labels.bmi_obese"

    # Mifflin-St Jeor equation
    base_bmr = (10.0 * profile.weight_kg) + (6.25 * profile.height_cm) - (5.0 * profile.age)
    bmr_val = base_bmr + (5.0 if profile.gender == "male" else -161.0)
    bmr = max(1000, round(bmr_val))

    multiplier = ACTIVITY_MULTIPLIERS.get(profile.days_per_week, 1.55)
    tdee = round(bmr * multiplier)

    if profile.goal == "bulk":
        target_kcal = tdee + 300
        protein_per_kg = 2.0
    elif profile.goal == "cut":
        target_kcal = max(1200, tdee - 450)
        protein_per_kg = 2.1
    else:
        target_kcal = tdee
        protein_per_kg = 1.7

    protein_g = round(profile.weight_kg * protein_per_kg)
    fat_g = round((target_kcal * 0.25) / 9.0)
    remaining_kcal = max(0, target_kcal - (protein_g * 4 + fat_g * 9))
    carbs_g = round(remaining_kcal / 4.0)

    return NutritionSummary(
        bmi=bmi,
        bmi_key=bmi_key,
        bmr=bmr,
        tdee=tdee,
        target_kcal=target_kcal,
        protein_g=protein_g,
        carbs_g=carbs_g,
        fat_g=fat_g,
    )
