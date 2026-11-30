import json

from django.apps import apps
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models.signals import post_delete, post_save, pre_save

from .context import current_actor
from .models import AuditLog
from .registry import AUDITED_MODELS, EXCLUDED_FIELDS


def _json_safe(value):
    try:
        return json.loads(json.dumps(value, cls=DjangoJSONEncoder))
    except TypeError:
        return str(value)


def _snapshot(instance):
    """Valeurs des champs de l'objet : {nom du champ: valeur sérialisable}."""
    return {
        field.name: _json_safe(field.value_from_object(instance))
        for field in instance._meta.concrete_fields
        if field.name not in EXCLUDED_FIELDS
    }


def _label(instance):
    return instance._meta.label_lower


def _repr(instance):
    try:
        return str(instance)[:200]
    except Exception:  # objet lié déjà supprimé (suppression en cascade)
        return f"{instance._meta.verbose_name} #{instance.pk}"


def _write(instance, action, changes):
    actor, actor_name, ip = current_actor()
    AuditLog.objects.create(
        actor=actor,
        actor_name=actor_name,
        action=action,
        model_label=_label(instance),
        object_id=str(instance.pk),
        object_repr=_repr(instance),
        changes=changes,
        ip_address=ip,
    )


def remember_previous_values(sender, instance, raw=False, **kwargs):
    """Avant l'enregistrement : garde les valeurs actuelles de la base."""
    instance._audit_before = None
    if raw or instance._state.adding or instance.pk is None:
        return
    previous = sender._base_manager.filter(pk=instance.pk).first()
    if previous is not None:
        instance._audit_before = _snapshot(previous)


def log_save(sender, instance, created, raw=False, update_fields=None, **kwargs):
    if raw:  # chargement de fixtures
        return
    after = _snapshot(instance)
    if created:
        changes = {name: {"old": None, "new": value} for name, value in after.items() if value not in (None, "")}
        _write(instance, AuditLog.Action.CREATE, changes)
        return

    before = getattr(instance, "_audit_before", None) or {}
    names = after.keys() if update_fields is None else [n for n in after if n in update_fields]
    changes = {
        name: {"old": before.get(name), "new": after[name]}
        for name in names
        if before.get(name) != after[name]
    }
    if changes:  # un enregistrement sans changement réel ne laisse pas de trace
        _write(instance, AuditLog.Action.UPDATE, changes)


def log_delete(sender, instance, **kwargs):
    changes = {name: {"old": value, "new": None} for name, value in _snapshot(instance).items() if value not in (None, "")}
    _write(instance, AuditLog.Action.DELETE, changes)


def connect_audited_models():
    for label in AUDITED_MODELS:
        model = apps.get_model(label)
        uid = f"audit:{label}"
        pre_save.connect(remember_previous_values, sender=model, dispatch_uid=f"{uid}:pre")
        post_save.connect(log_save, sender=model, dispatch_uid=f"{uid}:save")
        post_delete.connect(log_delete, sender=model, dispatch_uid=f"{uid}:delete")
