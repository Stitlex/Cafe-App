-- roles.sql : ролі PostgreSQL та розмежування прав доступу
--
-- cafe_owner – власник БД (створюється Docker-образом з POSTGRES_USER)
-- cafe_app – обліковий запис веб-застосунку: лише DML, без DDL
-- cafe_readonly – лише читання (аналітика, звіти, резервні перевірки)
--
-- Паролі для навчального проєкту задані тут; у реальній системі
-- їх слід передавати через секрети / змінні середовища.

CREATE ROLE cafe_app LOGIN PASSWORD 'cafe_app_pass';
CREATE ROLE cafe_readonly LOGIN PASSWORD 'cafe_read_pass';

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO cafe_app, cafe_readonly;

-- Застосунок: читання й зміна даних, але не структури
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO cafe_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO cafe_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO cafe_app;

-- Оплати застосунок може лише додавати і читати
REVOKE UPDATE, DELETE ON payments FROM cafe_app;

-- Тільки читання
GRANT SELECT ON ALL TABLES IN SCHEMA public TO cafe_readonly;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO cafe_readonly;
REVOKE SELECT ON users FROM cafe_readonly;

-- Обмеження кількості з'єднань
ALTER ROLE cafe_app CONNECTION LIMIT 20;
ALTER ROLE cafe_readonly CONNECTION LIMIT 5;
