from django.db import models
from donations.models import Donation


class AIAnalysis(models.Model):
    """
    Stores AI-generated intelligence for each food donation:
    - Smart NGO matching suggestions with reasoning scores.
    - Food priority & urgency analysis based on prep time, category, and expiry.
    - AI-generated comprehensive donation description.
    - Required food safety disclaimer (AI does not certify food safety).
    """
    donation = models.OneToOneField(
        Donation,
        on_delete=models.CASCADE,
        related_name='ai_analysis'
    )
    predicted_urgency = models.CharField(
        max_length=20,
        default='medium',
        help_text="Urgency level computed by algorithm (low, medium, high, critical)"
    )
    urgency_score = models.FloatField(
        default=5.0,
        help_text="Calculated urgency score between 0.0 and 10.0"
    )
    urgency_reasoning = models.TextField(
        blank=True,
        help_text="Explanation of how the score was calculated based on time-to-perish and food type"
    )
    recommended_ngos_json = models.JSONField(
        default=list,
        blank=True,
        help_text="Ranked list of recommended NGOs with distance, capacity, match score, and reasoning"
    )
    generated_description = models.TextField(
        blank=True,
        help_text="AI enhanced donation description for recipient clarity"
    )
    safety_disclaimer = models.TextField(
        default=(
            "Notice: AI urgency and shelf-life analysis is an estimation based on donor inputs. "
            "AI does not certify food as safe. Physical inspection and proper hygiene practices "
            "must be performed by human volunteers prior to consumption."
        )
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "AI Donation Analysis"
        verbose_name_plural = "AI Donation Analyses"

    def __str__(self):
        return f"AI Analysis for Donation #{self.donation.id} ({self.predicted_urgency})"
