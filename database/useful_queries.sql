-- ============================================================
-- Handy queries for MySQL Workbench 8.0 CE (select one query, press Ctrl+Enter)
-- ============================================================
USE local_service_finder;

-- 1. See all tables
SHOW TABLES;

-- 2. Users: password_hash and phone_encrypted must look like gibberish (that is the proof of encryption)
SELECT user_id, full_name, email, LEFT(password_hash, 30) AS password_hash_start,
       LEFT(phone_encrypted, 30) AS phone_encrypted_start, role, created_at
FROM users;

-- 3. Who agreed to what
SELECT u.email, c.consent_type, c.is_granted, c.policy_version, c.updated_at
FROM consents c
JOIN users u ON u.user_id = c.user_id
ORDER BY u.email, c.consent_type;

-- 4. Full consent history (grants and withdrawals)
SELECT u.email, h.consent_type, h.action, h.policy_version, h.ip_address, h.created_at
FROM consent_history h
JOIN users u ON u.user_id = h.user_id
ORDER BY h.created_at DESC;

-- 5. Saved locations are encrypted too
SELECT user_id, LEFT(latitude_encrypted, 30) AS lat_encrypted_start, saved_at FROM user_locations;

-- 6. Recent security events
SELECT l.log_id, u.email, l.event, l.created_at
FROM security_logs l
LEFT JOIN users u ON u.user_id = l.user_id
ORDER BY l.created_at DESC
LIMIT 50;

-- 7. Locked accounts
SELECT user_id, email, failed_attempts, locked_until FROM users WHERE locked_until > NOW();

-- 8. Unlock an account by hand (replace the email)
UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE email = 'someone@example.com';

-- 9. Prove "delete my data" works: delete one user, the child rows go away by ON DELETE CASCADE
-- DELETE FROM users WHERE email = 'someone@example.com';

-- 10. Start again from zero (deletes ALL data - keep commented unless you really want this)
-- DROP DATABASE local_service_finder;

-- ============================================================
-- User Story 2.2 - Search with Suggestions
-- ============================================================

-- A. Providers per category (only approved providers are searchable)
SELECT c.name AS category, COUNT(p.provider_id) AS approved_providers
FROM categories c
LEFT JOIN providers p ON p.category_id = c.category_id AND p.status = 'approved'
GROUP BY c.category_id, c.name;

-- B. The search used by the app, tried by hand for the keyword 'plumb'
SELECT p.full_name, c.name AS category, p.rating, p.location
FROM providers p
JOIN categories c ON c.category_id = p.category_id
WHERE p.status = 'approved'
  AND (p.full_name LIKE '%plumb%' OR c.name LIKE '%plumb%' OR p.location LIKE '%plumb%'
       OR EXISTS (SELECT 1 FROM provider_services s
                  WHERE s.provider_id = p.provider_id AND s.service_name LIKE '%plumb%'))
ORDER BY p.rating DESC;

-- C. Suggestions for the letters 'el'
SELECT 'category' AS kind, name AS label FROM categories WHERE name LIKE 'el%'
UNION ALL
SELECT 'service', service_name FROM provider_services WHERE service_name LIKE 'el%' GROUP BY service_name
UNION ALL
SELECT 'provider', full_name FROM providers WHERE status = 'approved' AND full_name LIKE 'el%';
