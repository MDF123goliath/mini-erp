from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    """Trace d'une création, d'une modification ou d'une suppression.

    Une entrée n'est jamais modifiée ni supprimée par l'application : le journal
    ne sert que si on peut lui faire confiance.
    """

    class Action(models.TextChoices):
        CREATE = "create", "Création"
        UPDATE = "update", "Modification"
        DELETE = "delete", "Suppression"

    timestamp = models.DateTimeField("date", default=timezone.now, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    # Copie du nom au moment de l'action : reste lisible si le compte est supprimé ou renommé.
    actor_name = models.CharField("nom de l'utilisateur", max_length=150, blank=True)
    action = models.CharField("action", max_length=10, choices=Action.choices)
    model_label = models.CharField("type d'élément", max_length=100, db_index=True)
    object_id = models.CharField("identifiant", max_length=64)
    object_repr = models.CharField("élément", max_length=200, blank=True)
    # {champ: {"old": ancienne valeur, "new": nouvelle valeur}}
    changes = models.JSONField("changements", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("adresse IP", null=True, blank=True)

    class Meta:
        db_table = "audit_log"
        ordering = ["-timestamp", "-id"]
        indexes = [models.Index(fields=["model_label", "object_id"])]

    def __str__(self):
        return f"{self.get_action_display()} {self.model_label} #{self.object_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Le journal d'audit est en lecture seule.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Le journal d'audit est en lecture seule.")
