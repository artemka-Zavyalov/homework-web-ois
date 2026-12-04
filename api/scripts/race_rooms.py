import asyncio
import httpx

URL = "http://localhost:8000/api/events"

# Три разных мероприятия в одну и ту же аудиторию (room_id=1) на одно время
PAYLOADS = [
    {
        "club_id": 1,
        "room_id": 1,
        "title": f"Гонка за аудиторию #{i}",
        "description": "Тест состояния гонки",
        "starts_at": "2026-11-25T14:00:00+07:00",
        "ends_at": "2026-11-25T16:00:00+07:00",
        "capacity": 20,
    }
    for i in range(1, 4)
]


async def create_event(client: httpx.AsyncClient, payload: dict, num: int):
    response = await client.post(URL, json=payload)
    print(f"Запрос #{num}: статус {response.status_code}, ответ: {response.text}")


async def main():
    async with httpx.AsyncClient() as client:
        tasks = [create_event(client, payload, i + 1) for i, payload in enumerate(PAYLOADS)]
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())