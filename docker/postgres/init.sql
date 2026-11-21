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
