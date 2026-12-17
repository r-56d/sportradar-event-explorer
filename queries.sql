-- Analytical SQL queries for the SportRadar Event Explorer

-- 1. Total number of competitions per category
SELECT c.category_name, COUNT(*) AS total_competitions
FROM Competitions co JOIN Categories c ON c.category_id = co.category_id
GROUP BY c.category_name ORDER BY total_competitions DESC;

-- 2. Distribution of competitions by type (singles / doubles / mixed)
SELECT COALESCE(type,'group (no type)') AS type, COUNT(*) AS n
FROM Competitions GROUP BY type ORDER BY n DESC;

-- 3. Distribution by gender
SELECT COALESCE(gender,'group (no gender)') AS gender, COUNT(*) AS n
FROM Competitions GROUP BY gender ORDER BY n DESC;

-- 4. Type x gender matrix
SELECT gender, type, COUNT(*) AS n
FROM Competitions WHERE type IS NOT NULL
GROUP BY gender, type ORDER BY gender, type;

-- 5. Top-level (parent) competitions and how many child events each has
SELECT p.competition_id, p.competition_name, COUNT(ch.competition_id) AS child_events
FROM Competitions p LEFT JOIN Competitions ch ON ch.parent_id = p.competition_id
WHERE p.parent_id IS NULL
GROUP BY p.competition_id, p.competition_name
ORDER BY child_events DESC;

-- 6. Parent competitions with no child events
SELECT p.competition_id, p.competition_name
FROM Competitions p LEFT JOIN Competitions ch ON ch.parent_id = p.competition_id
WHERE p.parent_id IS NULL AND ch.competition_id IS NULL;

-- 7. Category-wise count of doubles competitions
SELECT c.category_name, COUNT(*) AS doubles_events
FROM Competitions co JOIN Categories c ON c.category_id = co.category_id
WHERE co.type = 'doubles' GROUP BY c.category_name ORDER BY doubles_events DESC;

-- 8. All events under one tournament (change the search text)
SELECT competition_id, competition_name, type, gender
FROM Competitions WHERE competition_name LIKE '%Vienna%' ORDER BY competition_name;

-- 9. Categories with the highest share of women's competitions
SELECT c.category_name,
       ROUND(100.0 * SUM(co.gender = 'women') / COUNT(*), 1) AS pct_women
FROM Competitions co JOIN Categories c ON c.category_id = co.category_id
WHERE co.gender IS NOT NULL GROUP BY c.category_name ORDER BY pct_women DESC;

-- 10. Data-quality check: competitions pointing to a parent that is not in the table
SELECT co.competition_id, co.parent_id
FROM Competitions co LEFT JOIN Competitions p ON p.competition_id = co.parent_id
WHERE co.parent_id IS NOT NULL AND p.competition_id IS NULL;
