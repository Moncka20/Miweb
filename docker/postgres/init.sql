CREATE TABLE IF NOT EXISTS public.orders (
    order_id BIGSERIAL PRIMARY KEY,
    space_id INTEGER NOT NULL,
    space_name TEXT NOT NULL,
    user_email TEXT NOT NULL,
    hours INTEGER NOT NULL CHECK (hours > 0),
    price_per_hour NUMERIC(12, 2) NOT NULL CHECK (price_per_hour > 0),
    total_price NUMERIC(12, 2) NOT NULL CHECK (total_price > 0),
    status TEXT NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS orders_user_email_idx
    ON public.orders (user_email);

-- Tabla de Espacios de Coworking para el servicio de Inteligencia Artificial (Taller 6)
CREATE TABLE IF NOT EXISTS public.coworking_spaces (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    price_per_hour NUMERIC(12, 2) NOT NULL CHECK (price_per_hour >= 0),
    wifi BOOLEAN NOT NULL DEFAULT TRUE,
    space_type VARCHAR(100) NOT NULL DEFAULT 'OFICINA',
    description TEXT,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Inserción de espacios iniciales en la Base de Datos
INSERT INTO public.coworking_spaces (id, name, capacity, price_per_hour, wifi, space_type, description, is_available)
VALUES
    ('ESP001', 'Sala Ejecutiva', 6, 40000.00, TRUE, 'SALA_REUNIONES', 'Sala ejecutiva con pantalla 4K, pizarra de cristal y mesa de juntas.', TRUE),
    ('ESP002', 'Oficina Privada Alpha', 2, 25000.00, TRUE, 'OFICINA_PRIVADA', 'Oficina privada independiente con cerradura digital y dos escritorios ergonómicos.', TRUE),
    ('ESP003', 'Hot Desk Silicon Valley', 1, 8000.00, TRUE, 'ESCRITORIO_FLEX', 'Puesto flexible en zona abierta con tomas de corriente y café ilimitado.', TRUE),
    ('ESP004', 'Sala de Juntas Corporativa', 12, 75000.00, TRUE, 'SALA_REUNIONES', 'Amplia sala de reuniones con sistema de videoconferencia Logitech y climatización.', TRUE),
    ('ESP005', 'Espacio Creativo Brainstorm', 8, 50000.00, TRUE, 'SALA_CREATIVA', 'Ambiente dinámico con puffs móviles, pared de pizarra completa y smart TV.', TRUE),
    ('ESP006', 'Cabina Insonorizada Call Pod', 1, 12000.00, TRUE, 'CABINA_LLAMADAS', 'Cabina acústica privada para videollamadas confidenciales y concentración extrema.', TRUE),
    ('ESP007', 'Auditorio Innovación Tech', 40, 180000.00, TRUE, 'AUDITORIO', 'Auditorio para conferencias y meetups con proyector láser y sonido profesional.', TRUE),
    ('ESP008', 'Suite Corporativa Premium', 15, 95000.00, TRUE, 'OFICINA_PRIVADA', 'Espacio exclusivo para equipos consolidados con sala de reuniones interna.', TRUE),
    ('ESP009', 'Terraza Lounge & Networking', 25, 110000.00, TRUE, 'EVENTOS', 'Área semi-descubierta con bar, iluminación ambiental y vista panorámica.', TRUE),
    ('ESP010', 'Estudio Podcast & Multimedia', 4, 45000.00, TRUE, 'ESTUDIO_GRABACION', 'Estudio con tratamiento acústico profesional, micrófonos Shure y consola RodeCaster.', TRUE)
ON CONFLICT (id) DO NOTHING;

-- Tabla de Asignaciones y Reservas en Calendario con Valores Adicionales
CREATE TABLE IF NOT EXISTS public.space_assignments (
    id BIGSERIAL PRIMARY KEY,
    space_id VARCHAR(50) NOT NULL REFERENCES public.coworking_spaces(id) ON DELETE CASCADE,
    space_name VARCHAR(255) NOT NULL,
    assignment_date DATE NOT NULL,
    start_time VARCHAR(10) NOT NULL DEFAULT '09:00',
    hours INTEGER NOT NULL CHECK (hours > 0),
    user_email VARCHAR(255) NOT NULL DEFAULT 'usuario@coworking.com',
    base_price NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    additional_value NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    additional_value_concept TEXT DEFAULT '',
    total_price NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    status VARCHAR(50) NOT NULL DEFAULT 'CONFIRMADA',
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Sembrado inicial de asignaciones para el calendario
INSERT INTO public.space_assignments 
    (id, space_id, space_name, assignment_date, start_time, hours, user_email, base_price, additional_value, additional_value_concept, total_price, status, notes)
VALUES
    (1, 'ESP001', 'Sala Ejecutiva', '2026-11-21', '09:00', 3, 'gerencia@empresa.com', 120000.00, 30000.00, 'Servicio de Café Gourmet y Proyector 4K', 150000.00, 'CONFIRMADA', 'Reunión trimestral de directivos'),
    (2, 'ESP005', 'Espacio Creativo Brainstorm', '2026-11-21', '14:00', 2, 'equipo.design@tech.io', 100000.00, 15000.00, 'Kit de Pizarra y Marcadores Especiales', 115000.00, 'CONFIRMADA', 'Taller de diseño de producto'),
    (3, 'ESP002', 'Oficina Privada Alpha', '2026-11-22', '08:00', 4, 'consultor@finanzas.com', 100000.00, 0.00, '', 100000.00, 'CONFIRMADA', 'Jornada de auditoría contable'),
    (4, 'ESP004', 'Sala de Juntas Corporativa', '2026-11-23', '10:00', 4, 'junta@corporativo.com', 300000.00, 60000.00, 'Sistema de Videoconferencia Logitech y Asistente IT', 360000.00, 'CONFIRMADA', 'Asamblea general de accionistas'),
    (5, 'ESP010', 'Estudio Podcast & Multimedia', '2026-11-24', '15:00', 2, 'creadores@podcast.co', 90000.00, 25000.00, 'Ingeniero de Sonido y Masterización en Vivo', 115000.00, 'CONFIRMADA', 'Grabación de episodio especial'),
    (6, 'ESP007', 'Auditorio Innovación Tech', '2026-11-26', '16:00', 3, 'comunidad@devcolombia.org', 540000.00, 85000.00, 'Transmisión en Streaming Multi-cámara', 625000.00, 'CONFIRMADA', 'Meetup de Inteligencia Artificial'),
    (7, 'ESP003', 'Hot Desk Silicon Valley', '2026-11-27', '09:00', 8, 'freelancer@remoto.com', 64000.00, 10000.00, 'Pase diario para Locker de Seguridad', 74000.00, 'CONFIRMADA', 'Día completo de trabajo enfocado'),
    (8, 'ESP006', 'Cabina Insonorizada Call Pod', '2026-11-28', '11:00', 2, 'ventas@saas.com', 24000.00, 0.00, '', 24000.00, 'CONFIRMADA', 'Demostración de producto con cliente')
ON CONFLICT (id) DO NOTHING;

SELECT setval('public.space_assignments_id_seq', (SELECT COALESCE(MAX(id), 1) FROM public.space_assignments));
