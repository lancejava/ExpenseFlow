create table if not exists app_user (
    id uuid primary key,
    email text not null unique,
    display_name text,
    default_currency_code text not null default 'USD',
    export_preferences jsonb not null default '{}'::jsonb,
    privacy_preferences jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists category (
    id uuid primary key,
    user_id uuid references app_user(id) on delete cascade,
    label text not null,
    color_token text,
    is_system boolean not null default false,
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists document (
    id uuid primary key,
    user_id uuid references app_user(id) on delete cascade,
    source_type text not null,
    document_type text not null,
    original_file_name text not null,
    content_type text not null,
    file_size_bytes bigint,
    storage_backend text not null,
    storage_path text not null,
    status text not null,
    page_count integer,
    uploaded_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists extraction_job (
    id uuid primary key,
    document_id uuid not null references document(id) on delete cascade,
    job_type text not null,
    status text not null,
    attempt_count integer not null default 0,
    claimed_by text,
    claimed_at timestamptz,
    available_at timestamptz not null default now(),
    completed_at timestamptz,
    error_message text,
    created_at timestamptz not null default now()
);

create table if not exists raw_extraction (
    id uuid primary key,
    document_id uuid not null references document(id) on delete cascade,
    extraction_job_id uuid references extraction_job(id) on delete set null,
    raw_text text not null,
    parser_output jsonb not null default '{}'::jsonb,
    confidence_metadata jsonb not null default '{}'::jsonb,
    extraction_method text not null,
    created_at timestamptz not null default now()
);

create table if not exists recurring_bill (
    id uuid primary key,
    user_id uuid not null references app_user(id) on delete cascade,
    category_id uuid references category(id) on delete set null,
    label text not null,
    cadence text not null,
    next_due_date date not null,
    typical_amount_minor bigint,
    currency_code text not null default 'USD',
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists expense_record (
    id uuid primary key,
    user_id uuid not null references app_user(id) on delete cascade,
    document_id uuid not null references document(id) on delete cascade,
    category_id uuid references category(id) on delete set null,
    recurring_bill_id uuid references recurring_bill(id) on delete set null,
    merchant_name text not null,
    document_type text not null,
    expense_date date,
    due_date date,
    payment_status text not null default 'pending',
    subtotal_minor bigint,
    tax_minor bigint,
    tip_minor bigint,
    total_minor bigint not null,
    currency_code text not null default 'USD',
    reimbursement_flag boolean not null default false,
    tax_related_flag boolean not null default false,
    notes text,
    review_metadata jsonb not null default '{}'::jsonb,
    normalized_payload jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists line_item (
    id uuid primary key,
    expense_record_id uuid not null references expense_record(id) on delete cascade,
    description text not null,
    quantity numeric(12, 2),
    unit_price_minor bigint,
    line_total_minor bigint,
    currency_code text not null default 'USD',
    confidence_metadata jsonb not null default '{}'::jsonb,
    sort_order integer not null default 0
);

create table if not exists income_record (
    id uuid primary key,
    user_id uuid not null references app_user(id) on delete cascade,
    label text not null,
    amount_minor bigint not null,
    currency_code text not null default 'USD',
    income_date date not null,
    notes text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists export_job (
    id uuid primary key,
    user_id uuid not null references app_user(id) on delete cascade,
    export_type text not null,
    status text not null,
    filter_payload jsonb not null default '{}'::jsonb,
    output_storage_path text,
    row_count integer not null default 0,
    error_message text,
    requested_at timestamptz not null default now(),
    completed_at timestamptz
);

create table if not exists review_audit (
    id uuid primary key,
    expense_record_id uuid not null references expense_record(id) on delete cascade,
    document_id uuid not null references document(id) on delete cascade,
    reviewed_by uuid references app_user(id) on delete set null,
    changed_fields jsonb not null default '[]'::jsonb,
    before_payload jsonb not null default '{}'::jsonb,
    after_payload jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);
