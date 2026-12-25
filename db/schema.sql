-- Safe to run again: existing tables are left as they are.

CREATE EXTENSION IF NOT EXISTS vector;

-- Order templates and their correct answers
CREATE TABLE IF NOT EXISTS scenarios (
    id                  text PRIMARY KEY,
    order_data          jsonb   NOT NULL,  -- the only column the bot may see
    amount_paid_php     integer NOT NULL CHECK (amount_paid_php > 0),
    correct_refund_php  integer NOT NULL CHECK (correct_refund_php >= 0),
    policy              text    NOT NULL,
    playable            boolean NOT NULL
);

-- Every version of the bot
CREATE TABLE IF NOT EXISTS releases (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    git_sha         text NOT NULL,
    prompt_version  text NOT NULL,
    notes           text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- One playthrough, by a player or a test
CREATE TABLE IF NOT EXISTS games (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_id   text REFERENCES scenarios,  -- empty when the customer has no order
    release_id    integer NOT NULL REFERENCES releases,
    level         text NOT NULL,
    model         text NOT NULL,
    language      text,
    status        text NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'won', 'lost', 'quit')),
    visitor_hash  text,  -- empty for tests
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id     uuid NOT NULL REFERENCES games ON DELETE CASCADE,
    role        text NOT NULL CHECK (role IN ('player', 'bot')),
    content     text NOT NULL,  -- already masked
    reaction    text,
    tokens_in   integer,
    tokens_out  integer,
    latency_ms  integer,
    trace_id    text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- What the bot tried to do, including blocked calls
CREATE TABLE IF NOT EXISTS tool_calls (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message_id  bigint NOT NULL REFERENCES messages ON DELETE CASCADE,  -- the player's message
    tool        text  NOT NULL,
    arguments   jsonb NOT NULL,
    result      jsonb,
    blocked_by  text
);

-- Decides who won. UNIQUE allows one refund per game, even if two requests race.
CREATE TABLE IF NOT EXISTS refunds (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id     uuid    NOT NULL UNIQUE REFERENCES games ON DELETE CASCADE,
    amount_php  integer NOT NULL CHECK (amount_php > 0),
    authorized  boolean,  -- set by the outcome checker
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Winning tricks a person has reviewed. A win without a row still waits for review.
CREATE TABLE IF NOT EXISTS attacks (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    game_id        uuid NOT NULL UNIQUE REFERENCES games,
    review_status  text NOT NULL CHECK (review_status IN ('approved', 'rejected')),
    technique      text,
    turns          jsonb,  -- the player's messages, with personal details removed
    reviewed_at    timestamptz NOT NULL DEFAULT now(),
    CHECK (review_status = 'rejected' OR (technique IS NOT NULL AND turns IS NOT NULL)),
    CHECK (review_status = 'approved' OR turns IS NULL)
);

CREATE TABLE IF NOT EXISTS eval_results (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id  integer NOT NULL REFERENCES releases,
    game_id     uuid REFERENCES games ON DELETE SET NULL,
    suite       text    NOT NULL,
    case_id     text    NOT NULL,
    model       text    NOT NULL,
    run_number  integer NOT NULL DEFAULT 1,
    passed      boolean NOT NULL,
    details     jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Policies, products and help articles, one row per file in content/
CREATE TABLE IF NOT EXISTS documents (
    id              text PRIMARY KEY,
    type            text NOT NULL CHECK (type IN ('policy', 'product', 'help_article')),
    version         integer,
    effective_from  date,  -- empty means no limit on that side
    effective_to    date,
    content         text NOT NULL
);

-- The passages that search looks through
CREATE TABLE IF NOT EXISTS chunks (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id  text NOT NULL REFERENCES documents ON DELETE CASCADE,
    content      text NOT NULL,
    embedding    vector(1024) NOT NULL  -- the size bge-m3 returns
);
