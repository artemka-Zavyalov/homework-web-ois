-- 1. Клубы и их афиша: количество опубликованных мероприятий для каждого клуба.
-- Включает клубы без опубликованных мероприятий (со значением 0).
-- Сортировка по количеству опубликованных мероприятий по убыванию.
SELECT
    c.name,
    COUNT(e.id) AS published
FROM clubs c
LEFT JOIN events e ON c.id = e.club_id AND e.status = 'published'
GROUP BY c.id, c.name
ORDER BY published DESC;


-- 2. Организаторы: список организаторов и клубов, которые они ведут,
-- перечисленных через запятую в алфавитном порядке.
SELECT
    u.full_name,
    STRING_AGG(c.name, ', ' ORDER BY c.name) AS clubs
FROM users u
JOIN club_organizers co ON u.id = co.user_id
JOIN clubs c ON co.club_id = c.id
GROUP BY u.id, u.full_name
ORDER BY u.full_name;


-- 3. Активные студенты: пользователи, имеющие две и более записи на мероприятия,
-- а также общее количество их записей.
SELECT
    u.full_name,
    COUNT(r.event_id) AS count
FROM users u
JOIN registrations r ON u.id = r.user_id
GROUP BY u.id, u.full_name
HAVING COUNT(r.event_id) >= 2
ORDER BY u.full_name;


-- 4. Загрузка аудиторий в ноябре 2026: суммарное количество часов,
-- занятых мероприятиями в статусах 'pending' и 'published' (отмененные исключены).
-- Для аудиторий без мероприятий возвращается 0.00.
SELECT
    r.name,
    ROUND(COALESCE(SUM(EXTRACT(epoch FROM (e.ends_at - e.starts_at)) / 3600), 0)::numeric, 2) AS hours
FROM rooms r
LEFT JOIN events e ON r.id = e.room_id
    AND e.status IN ('pending', 'published')
    AND e.starts_at >= '2026-11-01'
    AND e.starts_at < '2026-12-01'
GROUP BY r.id, r.name
ORDER BY hours DESC;


-- 5. Мероприятия с тегом «IT», отсортированные по времени начала.
SELECT
    e.title,
    e.starts_at
FROM events e
JOIN event_tags et ON e.id = et.event_id
JOIN tags t ON et.tag_id = t.id
WHERE t.name = 'IT'
ORDER BY e.starts_at;