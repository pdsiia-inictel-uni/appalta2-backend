"""Chat general (/chatbot/stream): sincronización pendiente y preguntas sin estación."""

import time

import pytest

from app.assistant.chat.memory import InMemoryConversationStore
from app.assistant.chat.service import ChatService, PendingSyncManager
from app.assistant.config import get_settings
from tests.assistant.conftest import NOW, FakeRepository, ScriptedLLM

pytestmark = pytest.mark.anyio
QUESTION = "¿cuántos reportes de arañita roja hay este mes?"


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeDiagnosisRepo:
    def query_diagnosis_analytics(self, **kwargs):
        return {"metric": kwargs["metric"], "total_reportes": 3, "respuesta_directa": "Hay 3 reportes."}


def make_service():
    return ChatService(get_settings(), ScriptedLLM([]), FakeRepository(), InMemoryConversationStore(4, 60, 10),
                       diagnosis_repo=FakeDiagnosisRepo(), clock=lambda: NOW)


async def result_of(stream):
    return [event async for event in stream][-1].result


async def test_pending_sync_survives_questions_of_other_users():
    service = make_service()
    first = await result_of(service.general_ask_stream(QUESTION, "ana", "s1"))
    assert first.action_required == "SYNC_DIAGNOSES"
    await result_of(service.general_ask_stream("hola", "luis", "s2"))
    resumed = await result_of(service.resume_after_sync(first.action_id, "ana", "s1", 2))
    assert resumed.answer == "Hay 3 reportes."


async def test_pending_sync_is_single_use_and_private():
    service = make_service()
    first = await result_of(service.general_ask_stream(QUESTION, "ana", "s1"))
    for user, session in (("luis", "s1"), ("ana", "otra")):
        with pytest.raises(ValueError):
            await result_of(service.resume_after_sync(first.action_id, user, session))
    await result_of(service.resume_after_sync(first.action_id, "ana", "s1"))
    with pytest.raises(ValueError):
        await result_of(service.resume_after_sync(first.action_id, "ana", "s1"))


def test_pending_sync_expires_and_is_capped(monkeypatch):
    manager = PendingSyncManager()
    monkeypatch.setattr(PendingSyncManager, "MAX_PENDING", 2)
    ids = [manager.create("ana", "s", str(i)).action_id for i in range(3)]
    assert manager.take(ids[0], "ana", "s") is None and manager.take(ids[1], "ana", "s")
    now = time.monotonic()
    monkeypatch.setattr("app.assistant.chat.service.time.monotonic", lambda: now + 3600)
    assert manager.take(ids[2], "ana", "s") is None


@pytest.mark.parametrize("question", [
    "¿cuánto llovió ayer?", "datos de todas las estaciones", "/temp ayer", "/ayuda", "temperatura de EST999", "hola",
])
async def test_questions_without_station_never_fail(question):
    result = await result_of(make_service().general_ask_stream(question, "ana", "s1"))
    assert result.answer
