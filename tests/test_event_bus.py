import pytest

from watchme.core.event_bus import Event, EventBus


@pytest.mark.asyncio
async def test_event_bus_publish_subscribe():
    bus = EventBus()
    received = []

    async def handler(event: Event):
        received.append(event.data["value"])

    bus.subscribe("demo_event", handler)
    await bus.publish(Event(type="demo_event", data={"value": 42}, source="test"))

    assert received == [42]
    assert bus.get_subscription_count()["demo_event"] == 1
    assert bus.get_recent_events("demo_event", limit=1)[0].type == "demo_event"
