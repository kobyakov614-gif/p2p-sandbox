# P2P Sandbox Platform

Тестовая P2P-платформа: только виртуальные USD и тестовый актив SBX. Реальных платежей нет.

## Запуск
    cp .env.example .env     # поменяйте SECRET_KEY и пароли
    docker compose up --build
Приложение: http://localhost:8080 · API-документация: http://localhost:8080/api/docs
Администратор создаётся при старте из ADMIN_EMAIL / ADMIN_PASSWORD.

## Облако (Render / Railway / Fly.io / VPS)
- Backend (`backend/Dockerfile`): переменные `DATABASE_URL` (управляемый PostgreSQL), `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `CORS_ORIGINS`. Порт берётся из `PORT`. Проверка: `GET /api/health`.
- Frontend (`frontend/Dockerfile`): переменная `BACKEND_URL` — внутренний адрес backend; nginx проксирует `/api`.
- Для продакшена: HTTPS на уровне платформы, миграции через Alembic вместо `create_all`, ограничение запросов (rate limit).

## Логика
- Регистрация даёт стартовый бонус (USD и SBX). Пополнение/вывод — тестовые, без внешних систем.
- Заявка блокирует средства (купить — USD, продать — SBX). Другой пользователь принимает заявку — сделка исполняется атомарно. Отмена возвращает заблокированное.
- Администратор: статистика, блокировка и роли пользователей, корректировка балансов, отмена любых заявок, все операции.
