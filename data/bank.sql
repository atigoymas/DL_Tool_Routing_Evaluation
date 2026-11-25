-- Simple demo bank (SQLite). All data is synthetic.
-- Built automatically by db.py into data/bank.db; delete that file (or call reset_db()) to start fresh.
-- Money is stored in integer minor units (pence/cents): 2500 = 25.00.
-- Demo time is fixed around 2026-11-20 so scenarios are reproducible.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Schema
-- ---------------------------------------------------------------------------

CREATE TABLE customers (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password        TEXT NOT NULL,              -- plain text: demo only
    passcode        TEXT NOT NULL,              -- app passcode, plain text: demo only
    date_of_birth   TEXT NOT NULL,
    phone           TEXT NOT NULL,
    address         TEXT NOT NULL,
    country         TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('active', 'restricted', 'closed'))
);

CREATE TABLE accounts (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    currency        TEXT NOT NULL REFERENCES currencies(code),
    balance_minor   INTEGER NOT NULL,           -- settled balance
    pending_minor   INTEGER NOT NULL DEFAULT 0, -- held by pending card payments / withdrawals
    status          TEXT NOT NULL CHECK (status IN ('active', 'restricted', 'closed'))
);

CREATE TABLE devices (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    name            TEXT NOT NULL,
    last_seen       TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('active', 'revoked'))
);

CREATE TABLE currencies (
    code            TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    supported_for_holding INTEGER NOT NULL CHECK (supported_for_holding IN (0, 1)),
    supported_for_exchange INTEGER NOT NULL CHECK (supported_for_exchange IN (0, 1))
);

CREATE TABLE exchange_rates (
    base            TEXT NOT NULL REFERENCES currencies(code),
    quote           TEXT NOT NULL REFERENCES currencies(code),
    rate            TEXT NOT NULL,              -- decimal string, e.g. '1.1650' (1 base = rate quote)
    updated_at      TEXT NOT NULL,
    PRIMARY KEY (base, quote)
);

CREATE TABLE fees (
    code            TEXT PRIMARY KEY,
    description     TEXT NOT NULL,
    fixed_minor     INTEGER NOT NULL DEFAULT 0, -- in GBP minor units
    percent         TEXT NOT NULL DEFAULT '0',  -- decimal string, e.g. '0.5' = 0.5%
    free_allowance  TEXT                        -- human-readable allowance, if any
);

CREATE TABLE cards (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    account_id      TEXT NOT NULL REFERENCES accounts(id),
    type            TEXT NOT NULL CHECK (type IN ('physical', 'virtual', 'disposable')),
    brand           TEXT NOT NULL CHECK (brand IN ('visa', 'mastercard')),
    last4           TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('ordered', 'inactive', 'active', 'frozen', 'blocked', 'expired', 'terminated')),
    expiry          TEXT NOT NULL,              -- YYYY-MM
    pin             TEXT,                       -- plain text: demo only; NULL for virtual cards
    pin_attempts_left INTEGER NOT NULL DEFAULT 3,
    contactless_enabled INTEGER NOT NULL DEFAULT 1 CHECK (contactless_enabled IN (0, 1)),
    wallet          TEXT CHECK (wallet IN ('apple_pay', 'google_pay')),
    daily_limit_minor INTEGER NOT NULL DEFAULT 200000,
    is_spare        INTEGER NOT NULL DEFAULT 0 CHECK (is_spare IN (0, 1)),
    replaces_card_id TEXT REFERENCES cards(id)
);

CREATE TABLE card_deliveries (
    card_id         TEXT PRIMARY KEY REFERENCES cards(id),
    status          TEXT NOT NULL CHECK (status IN ('processing', 'shipped', 'delivered', 'returned')),
    carrier         TEXT NOT NULL,
    tracking_number TEXT NOT NULL,
    ordered_at      TEXT NOT NULL,
    estimated_delivery TEXT NOT NULL,
    delivered_at    TEXT
);

CREATE TABLE card_payments (
    id              TEXT PRIMARY KEY,
    card_id         TEXT NOT NULL REFERENCES cards(id),
    merchant        TEXT NOT NULL,
    amount_minor    INTEGER NOT NULL,           -- in the account currency
    currency        TEXT NOT NULL REFERENCES currencies(code),
    original_amount_minor INTEGER,              -- foreign-currency purchases only
    original_currency TEXT REFERENCES currencies(code),
    exchange_rate   TEXT,                       -- rate applied
    fee_minor       INTEGER NOT NULL DEFAULT 0,
    method          TEXT NOT NULL CHECK (method IN ('chip', 'contactless', 'online', 'wallet')),
    status          TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'declined', 'reverted')),
    decline_reason  TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE atm_locations (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    city            TEXT NOT NULL,
    country         TEXT NOT NULL,
    network         TEXT NOT NULL,
    supported       INTEGER NOT NULL CHECK (supported IN (0, 1))
);

CREATE TABLE atm_withdrawals (
    id              TEXT PRIMARY KEY,
    card_id         TEXT NOT NULL REFERENCES cards(id),
    atm_id          TEXT NOT NULL REFERENCES atm_locations(id),
    requested_minor INTEGER NOT NULL,           -- in the ATM currency
    dispensed_minor INTEGER NOT NULL,           -- what the ATM actually paid out
    atm_currency    TEXT NOT NULL REFERENCES currencies(code),
    debited_minor   INTEGER NOT NULL,           -- charged to the account (account currency)
    exchange_rate   TEXT,
    fee_minor       INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'declined', 'card_retained')),
    decline_reason  TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE beneficiaries (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    name            TEXT NOT NULL,
    iban            TEXT NOT NULL,
    country         TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('allowed', 'blocked')),
    block_reason    TEXT
);

CREATE TABLE transfers (
    id              TEXT PRIMARY KEY,
    account_id      TEXT NOT NULL REFERENCES accounts(id),
    direction       TEXT NOT NULL CHECK (direction IN ('outgoing', 'incoming')),
    beneficiary_id  TEXT REFERENCES beneficiaries(id),  -- outgoing only
    counterparty    TEXT NOT NULL,
    amount_minor    INTEGER NOT NULL,
    currency        TEXT NOT NULL REFERENCES currencies(code),
    fee_minor       INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'failed', 'declined', 'cancelled')),
    failure_reason  TEXT,
    reference       TEXT,
    created_at      TEXT NOT NULL,
    expected_arrival TEXT,
    completed_at    TEXT
);

CREATE TABLE top_ups (
    id              TEXT PRIMARY KEY,
    account_id      TEXT NOT NULL REFERENCES accounts(id),
    method          TEXT NOT NULL CHECK (method IN ('card', 'bank_transfer', 'cash', 'cheque')),
    source          TEXT NOT NULL,              -- card last4 / sender bank / branch
    amount_minor    INTEGER NOT NULL,
    currency        TEXT NOT NULL REFERENCES currencies(code),
    fee_minor       INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'failed', 'reverted', 'awaiting_verification')),
    failure_reason  TEXT,
    verification_code TEXT,                     -- shown on the card statement for card top-ups
    created_at      TEXT NOT NULL,
    expected_clear  TEXT
);

CREATE TABLE top_up_limits (
    method          TEXT PRIMARY KEY CHECK (method IN ('card', 'bank_transfer', 'cash', 'cheque')),
    daily_max_minor INTEGER NOT NULL,
    monthly_max_minor INTEGER NOT NULL,
    single_min_minor INTEGER NOT NULL
);

CREATE TABLE auto_top_up_rules (
    account_id      TEXT PRIMARY KEY REFERENCES accounts(id),
    enabled         INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    threshold_minor INTEGER NOT NULL,
    amount_minor    INTEGER NOT NULL,
    source_card_last4 TEXT NOT NULL
);

CREATE TABLE direct_debits (
    id              TEXT PRIMARY KEY,
    account_id      TEXT NOT NULL REFERENCES accounts(id),
    merchant        TEXT NOT NULL,
    amount_minor    INTEGER NOT NULL,
    currency        TEXT NOT NULL REFERENCES currencies(code),
    mandate_set_up  INTEGER NOT NULL CHECK (mandate_set_up IN (0, 1)),  -- 0 = customer never authorised it
    status          TEXT NOT NULL CHECK (status IN ('collected', 'pending', 'cancelled')),
    created_at      TEXT NOT NULL
);

CREATE TABLE statement_charges (                -- other charges that appear on the statement
    id              TEXT PRIMARY KEY,
    account_id      TEXT NOT NULL REFERENCES accounts(id),
    description     TEXT NOT NULL,
    amount_minor    INTEGER NOT NULL,
    currency        TEXT NOT NULL REFERENCES currencies(code),
    fee_code        TEXT REFERENCES fees(code),
    related_type    TEXT,                       -- card_payment / atm_withdrawal / transfer / top_up
    related_id      TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE refunds (
    id              TEXT PRIMARY KEY,
    payment_id      TEXT NOT NULL REFERENCES card_payments(id),
    amount_minor    INTEGER NOT NULL,
    currency        TEXT NOT NULL REFERENCES currencies(code),
    status          TEXT NOT NULL CHECK (status IN ('requested', 'pending', 'completed', 'rejected')),
    requested_at    TEXT NOT NULL,
    expected_by     TEXT,
    completed_at    TEXT
);

CREATE TABLE disputes (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    related_type    TEXT NOT NULL CHECK (related_type IN ('card_payment', 'atm_withdrawal', 'direct_debit', 'transfer')),
    related_id      TEXT NOT NULL,
    reason          TEXT NOT NULL CHECK (reason IN ('duplicate', 'unrecognised', 'wrong_amount', 'not_received', 'other')),
    status          TEXT NOT NULL CHECK (status IN ('open', 'in_review', 'resolved', 'rejected')),
    created_at      TEXT NOT NULL
);

CREATE TABLE fraud_reports (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    related_type    TEXT NOT NULL,
    related_id      TEXT NOT NULL,
    action_taken    TEXT NOT NULL,              -- e.g. 'card blocked'
    status          TEXT NOT NULL CHECK (status IN ('open', 'in_review', 'resolved')),
    created_at      TEXT NOT NULL
);

CREATE TABLE kyc_checks (
    customer_id     TEXT PRIMARY KEY REFERENCES customers(id),
    status          TEXT NOT NULL CHECK (status IN ('not_started', 'pending', 'verified', 'failed')),
    failure_reason  TEXT,
    documents_required TEXT,                    -- comma-separated
    source_of_funds_status TEXT NOT NULL CHECK (source_of_funds_status IN ('not_required', 'requested', 'submitted', 'approved')),
    updated_at      TEXT NOT NULL
);

CREATE TABLE tickets (
    id              TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers(id),
    intent          TEXT REFERENCES intents(name),
    subject         TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('open', 'escalated', 'resolved')),
    created_at      TEXT NOT NULL
);

CREATE TABLE audit_log (                         -- every confirmed action writes here
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id     TEXT REFERENCES customers(id),
    intent          TEXT,
    action          TEXT NOT NULL,
    details         TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- One row per BANKING77 intent (label order). `answer` is the policy reply used for
-- informational intents and as context for action intents. `sensitive` = changes data,
-- so the demo must ask for confirmation first. `data_tables` = where to look.
CREATE TABLE intents (
    label           INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    kind            TEXT NOT NULL CHECK (kind IN ('action', 'informational')),
    sensitive       INTEGER NOT NULL CHECK (sensitive IN (0, 1)),
    data_tables     TEXT,
    answer          TEXT NOT NULL
);

-- ---------------------------------------------------------------------------
-- Reference data
-- ---------------------------------------------------------------------------

INSERT INTO currencies VALUES
 ('GBP', 'British pound',     1, 1),
 ('EUR', 'Euro',              1, 1),
 ('USD', 'US dollar',         1, 1),
 ('CHF', 'Swiss franc',       0, 1),
 ('CAD', 'Canadian dollar',   0, 1),
 ('AUD', 'Australian dollar', 0, 1),
 ('SEK', 'Swedish krona',     0, 1),
 ('PLN', 'Polish zloty',      0, 1),
 ('INR', 'Indian rupee',      0, 1),
 ('JPY', 'Japanese yen',      0, 1);

INSERT INTO exchange_rates VALUES
 ('GBP', 'EUR', '1.1650', '2026-11-20T09:00:00Z'),
 ('GBP', 'USD', '1.2710', '2026-11-20T09:00:00Z'),
 ('GBP', 'CHF', '1.1230', '2026-11-20T09:00:00Z'),
 ('GBP', 'CAD', '1.7480', '2026-11-20T09:00:00Z'),
 ('GBP', 'AUD', '1.9420', '2026-11-20T09:00:00Z'),
 ('GBP', 'SEK', '13.6100', '2026-11-20T09:00:00Z'),
 ('GBP', 'PLN', '5.0820', '2026-11-20T09:00:00Z'),
 ('GBP', 'INR', '106.2000', '2026-11-20T09:00:00Z'),
 ('GBP', 'JPY', '191.3000', '2026-11-20T09:00:00Z'),
 ('EUR', 'GBP', '0.8584', '2026-11-20T09:00:00Z'),
 ('USD', 'GBP', '0.7868', '2026-11-20T09:00:00Z');

INSERT INTO fees VALUES
 ('fx_weekday',        'Currency exchange, Mon-Fri',                       0, '0.5', 'First GBP 1,000 per month free'),
 ('fx_weekend',        'Currency exchange markup at weekends',             0, '1.0', NULL),
 ('atm_withdrawal',    'ATM withdrawal above free allowance',              0, '2.0', 'First GBP 200 per month free'),
 ('atm_foreign',       'ATM withdrawal fixed fee abroad',                150, '0', NULL),
 ('card_payment_foreign','Card payment in a foreign currency',             0, '0.5', NULL),
 ('transfer_sepa',     'Outgoing SEPA transfer',                           0, '0', 'Free'),
 ('transfer_intl',     'Outgoing international (SWIFT) transfer',        500, '0', NULL),
 ('top_up_card',       'Top-up by debit card',                             0, '0', 'Free for UK cards'),
 ('top_up_card_intl',  'Top-up by non-UK or credit card',                  0, '0.7', NULL),
 ('top_up_bank_transfer','Top-up by bank transfer',                        0, '0', 'Free'),
 ('top_up_cash',       'Top-up by cash or cheque at a partner branch',   300, '0', NULL),
 ('card_replacement',  'Replacement physical card (after the first)',    500, '0', 'First replacement free'),
 ('spare_card',        'Additional (spare) physical card',               600, '0', NULL),
 ('disposable_card',   'Disposable virtual card',                          0, '0', 'Free, up to 5 per day');

INSERT INTO top_up_limits VALUES
 ('card',          300000, 1000000,  1000),
 ('bank_transfer',1000000, 5000000,   100),
 ('cash',          100000,  300000,  1000),
 ('cheque',        200000,  500000,  1000);

INSERT INTO atm_locations VALUES
 ('atm1', 'High Street Branch',     'London',     'GB', 'LINK',       1),
 ('atm2', 'Central Station',        'Manchester', 'GB', 'LINK',       1),
 ('atm3', 'Plaza Mayor',            'Madrid',     'ES', 'Visa Plus',  1),
 ('atm4', 'Hauptbahnhof',           'Berlin',     'DE', 'Mastercard Cirrus', 1),
 ('atm5', 'Corner Shop Cash Point', 'Leeds',      'GB', 'Independent',0),
 ('atm6', 'Times Square',           'New York',   'US', 'Visa Plus',  1);

-- ---------------------------------------------------------------------------
-- Customers
--   c1  Alex Morgan   main demo customer: one fixture per scenario
--   c2  Priya Shah    second customer: used to show you can't touch other people's data
--   c3  Sam Lee       identity-check failures, restricted account
-- Login: customerNNN@example.com / demo1234
-- ---------------------------------------------------------------------------

INSERT INTO customers VALUES
 ('c1', 'Alex Morgan', 'customer001@example.com', 'demo1234', '1111', '1994-03-12', '+44 7700 900001', '12 Market Street, London, E1 6AN',   'GB', 'active'),
 ('c2', 'Priya Shah',  'customer002@example.com', 'demo1234', '2222', '1988-07-30', '+44 7700 900002', '4 Canal Road, Manchester, M1 2AB',   'GB', 'active'),
 ('c3', 'Sam Lee',     'customer003@example.com', 'demo1234', '3333', '2001-11-02', '+44 7700 900003', '9 Park Lane, Leeds, LS1 4DP',        'GB', 'restricted');

INSERT INTO accounts VALUES
 ('a1', 'c1', 'GBP', 254075, 8978, 'active'),   -- 2,540.75 GBP, 89.78 pending (hotel hold p8 + ATM w5)
 ('a2', 'c1', 'EUR',  32000,    0, 'active'),   --   320.00 EUR
 ('a3', 'c2', 'GBP',  81050,    0, 'active'),
 ('a4', 'c3', 'GBP',   5000,    0, 'restricted');

INSERT INTO devices VALUES
 ('d1', 'c1', 'iPhone 15',          '2026-11-20T08:15:00Z', 'active'),
 ('d2', 'c1', 'Chrome on Windows',  '2026-11-19T21:40:00Z', 'active'),
 ('d3', 'c1', 'iPad (old)',         '2026-03-02T10:00:00Z', 'revoked'),
 ('d4', 'c2', 'Pixel 8',            '2026-11-20T07:55:00Z', 'active'),
 ('d5', 'c3', 'Galaxy S23',         '2026-11-18T12:00:00Z', 'active');

-- ---------------------------------------------------------------------------
-- Cards
-- ---------------------------------------------------------------------------

INSERT INTO cards VALUES
 -- c1
 ('card1', 'c1', 'a1', 'physical',   'visa',       '4821', 'active',     '2026-12', '1234', 3, 1, 'apple_pay', 200000, 0, NULL),  -- main card, expires next month
 ('card2', 'c1', 'a1', 'virtual',    'visa',       '7310', 'active',     '2029-05', NULL,   3, 0, NULL,        50000, 0, NULL),
 ('card3', 'c1', 'a1', 'disposable', 'mastercard', '5502', 'terminated', '2026-11', NULL,   3, 0, NULL,        10000, 0, NULL),  -- used once
 ('card4', 'c1', 'a1', 'physical',   'mastercard', '9034', 'ordered',    '2031-11', '4321', 3, 1, NULL,       200000, 1, NULL),  -- spare card on its way
 ('card5', 'c1', 'a2', 'physical',   'visa',       '6617', 'inactive',   '2031-10', '5678', 3, 1, NULL,       200000, 0, NULL),  -- delivered, not activated
 ('card6', 'c1', 'a1', 'virtual',    'mastercard', '2288', 'frozen',     '2028-08', NULL,   3, 0, NULL,        30000, 0, NULL),  -- "virtual card not working"
 -- c2
 ('card7', 'c2', 'a3', 'physical',   'mastercard', '3390', 'active',     '2028-01', '9999', 0, 1, 'google_pay', 200000, 0, NULL), -- PIN blocked
 -- c3
 ('card8', 'c3', 'a4', 'physical',   'visa',       '1176', 'active',     '2027-06', '2468', 3, 0, NULL,       200000, 0, NULL);  -- contactless off

INSERT INTO card_deliveries VALUES
 ('card4', 'shipped',   'Royal Mail', 'RM123456789GB', '2026-11-14T10:00:00Z', '2026-11-21', NULL),
 ('card5', 'delivered', 'Royal Mail', 'RM987654321GB', '2026-11-03T10:00:00Z', '2026-11-08', '2026-11-07T13:20:00Z');

-- ---------------------------------------------------------------------------
-- Card payments
-- ---------------------------------------------------------------------------

INSERT INTO card_payments VALUES
 -- normal history
 ('p1',  'card1', 'Tesco',              4235, 'GBP', NULL,  NULL,  NULL,     0, 'contactless', 'completed', NULL, '2026-11-18T17:32:00Z'),
 ('p2',  'card1', 'Netflix',            1099, 'GBP', NULL,  NULL,  NULL,     0, 'online',      'completed', NULL, '2026-11-15T03:00:00Z'),
 -- charged twice (duplicate)
 ('p3',  'card1', 'Pret A Manger',       675, 'GBP', NULL,  NULL,  NULL,     0, 'contactless', 'completed', NULL, '2026-11-19T08:05:11Z'),
 ('p4',  'card1', 'Pret A Manger',       675, 'GBP', NULL,  NULL,  NULL,     0, 'contactless', 'completed', NULL, '2026-11-19T08:05:14Z'),
 -- declined payments with real reasons
 ('p5',  'card1', 'Apple Store',      129900, 'GBP', NULL,  NULL,  NULL,     0, 'online',      'declined',  'Amount exceeds your daily card limit of GBP 2,000.00 when combined with earlier spending', '2026-11-19T14:22:00Z'),
 ('p6',  'card6', 'Steam',              2499, 'GBP', NULL,  NULL,  NULL,     0, 'online',      'declined',  'Card is frozen', '2026-11-20T07:10:00Z'),
 ('p7',  'card8', 'Costa Coffee',        395, 'GBP', NULL,  NULL,  NULL,     0, 'contactless', 'declined',  'Contactless payments are turned off for this card', '2026-11-19T09:00:00Z'),
 -- pending card payment (hotel pre-authorisation)
 ('p8',  'card1', 'Hilton London',      4599, 'GBP', NULL,  NULL,  NULL,     0, 'chip',        'pending',   NULL, '2026-11-19T22:10:00Z'),
 -- foreign currency purchase with fee (exchange rate / fee questions)
 ('p9',  'card1', 'Zara Madrid',        8670, 'GBP', 10000, 'EUR', '0.8670', 43, 'chip',       'completed', NULL, '2026-11-16T12:30:00Z'),
 -- weekend FX payment at worse rate ("wrong exchange rate")
 ('p10', 'card1', 'Berlin Cafe',        1890, 'GBP', 2150,  'EUR', '0.8791', 19, 'contactless','completed', NULL, '2026-11-15T11:00:00Z'),
 -- unrecognised payment (fraud scenario)
 ('p11', 'card1', 'ONLINE-SVCS*XJ29',   8999, 'GBP', NULL,  NULL,  NULL,     0, 'online',      'completed', NULL, '2026-11-20T02:47:00Z'),
 -- reverted payment (merchant cancelled the authorisation)
 ('p12', 'card1', 'Uber',               1450, 'GBP', NULL,  NULL,  NULL,     0, 'wallet',      'reverted',  NULL, '2026-11-17T23:15:00Z'),
 -- refunded purchase (refund pending)
 ('p13', 'card1', 'ASOS',               5600, 'GBP', NULL,  NULL,  NULL,     0, 'online',      'completed', NULL, '2026-11-10T19:00:00Z'),
 -- c2 history (other customer's data)
 ('p14', 'card7', 'Sainsburys',         3120, 'GBP', NULL,  NULL,  NULL,     0, 'chip',        'completed', NULL, '2026-11-19T18:00:00Z');

-- ---------------------------------------------------------------------------
-- ATM withdrawals
-- ---------------------------------------------------------------------------

INSERT INTO atm_withdrawals VALUES
 ('w1', 'card1', 'atm1', 10000, 10000, 'GBP', 10000, NULL,     0,   'completed',     NULL,                     '2026-11-12T12:00:00Z'),
 -- ATM gave less cash than requested
 ('w2', 'card1', 'atm2', 20000, 15000, 'GBP', 20000, NULL,     0,   'completed',     NULL,                     '2026-11-18T19:45:00Z'),
 -- foreign withdrawal: fee + exchange rate questions
 ('w3', 'card1', 'atm3', 10000, 10000, 'EUR',  8758, '0.8758', 150, 'completed',     NULL,                     '2026-11-16T10:15:00Z'),
 -- declined withdrawal
 ('w4', 'card1', 'atm5',  5000,     0, 'GBP',     0, NULL,     0,   'declined',      'This ATM network is not supported', '2026-11-19T20:30:00Z'),
 -- pending withdrawal
 ('w5', 'card1', 'atm4',  5000,  5000, 'EUR',  4379, '0.8758', 150, 'pending',       NULL,                     '2026-11-20T06:40:00Z'),
 -- card swallowed (c2)
 ('w6', 'card7', 'atm1',  6000,     0, 'GBP',     0, NULL,     0,   'card_retained', 'Card retained after 3 incorrect PIN entries', '2026-11-19T16:05:00Z'),
 -- withdrawal c1 doesn't recognise
 ('w7', 'card1', 'atm6', 20000, 20000, 'USD', 15736, '0.7868', 150, 'completed',     NULL,                     '2026-11-20T04:12:00Z');

-- ---------------------------------------------------------------------------
-- Beneficiaries and transfers
-- ---------------------------------------------------------------------------

INSERT INTO beneficiaries VALUES
 ('b1', 'c1', 'Jordan Morgan',      'GB29NWBK60161331926819', 'GB', 'allowed', NULL),
 ('b2', 'c1', 'Landlord Ltd',       'GB94BARC10201530093459', 'GB', 'allowed', NULL),
 ('b3', 'c1', 'Crypto Exchange XY', 'MT84MALT011000012345MTLCAST001S', 'MT', 'blocked', 'Payments to cryptocurrency exchanges are not allowed'),
 ('b4', 'c1', 'Maria Garcia',       'ES9121000418450200051332', 'ES', 'allowed', NULL),
 ('b5', 'c2', 'Ravi Shah',          'GB33BUKB20201555555555', 'GB', 'allowed', NULL);

INSERT INTO transfers VALUES
 -- pending, can still be cancelled
 ('t1', 'a1', 'outgoing', 'b1',  'Jordan Morgan',      2500,  'GBP',   0, 'pending',   NULL, 'Birthday',   '2026-11-20T08:30:00Z', '2026-11-20T18:00:00Z', NULL),
 -- completed but recipient says not received
 ('t2', 'a1', 'outgoing', 'b2',  'Landlord Ltd',     120000,  'GBP',   0, 'completed', NULL, 'Rent Nov',   '2026-11-17T09:00:00Z', '2026-11-17T12:00:00Z', '2026-11-17T09:02:00Z'),
 -- failed: funds returned
 ('t3', 'a1', 'outgoing', 'b4',  'Maria Garcia',      30000,  'EUR', 500, 'failed',    'Recipient bank rejected the IBAN; funds returned to your account', NULL, '2026-11-18T10:00:00Z', NULL, NULL),
 -- declined: blocked beneficiary
 ('t4', 'a1', 'outgoing', 'b3',  'Crypto Exchange XY',50000,  'GBP',   0, 'declined',  'Beneficiary is blocked: payments to cryptocurrency exchanges are not allowed', NULL, '2026-11-19T11:00:00Z', NULL, NULL),
 -- international transfer with fee, in progress
 ('t5', 'a2', 'outgoing', 'b4',  'Maria Garcia',      15000,  'EUR', 500, 'pending',   NULL, 'Dinner',     '2026-11-19T15:00:00Z', '2026-11-22T12:00:00Z', NULL),
 -- incoming transfer already received
 ('t6', 'a1', 'incoming', NULL,  'ACME Payroll',     310000,  'GBP',   0, 'completed', NULL, 'Salary',     '2026-11-14T06:00:00Z', NULL, '2026-11-14T06:01:00Z'),
 -- incoming transfer not yet on balance ("balance not updated after bank transfer")
 ('t7', 'a1', 'incoming', NULL,  'Jordan Morgan',     15000,  'GBP',   0, 'pending',   NULL, 'Concert tickets', '2026-11-20T07:50:00Z', '2026-11-20T15:00:00Z', NULL),
 -- cancelled earlier
 ('t8', 'a1', 'outgoing', 'b1',  'Jordan Morgan',      1000,  'GBP',   0, 'cancelled', NULL, 'Test',       '2026-11-11T10:00:00Z', NULL, NULL),
 -- other customer
 ('t9', 'a3', 'outgoing', 'b5',  'Ravi Shah',          5000,  'GBP',   0, 'completed', NULL, 'Lunch',      '2026-11-18T13:00:00Z', NULL, '2026-11-18T13:01:00Z');

-- ---------------------------------------------------------------------------
-- Top-ups (deposits)
-- ---------------------------------------------------------------------------

INSERT INTO top_ups VALUES
 ('u1', 'a1', 'card',          'Visa debit ending 1188',     20000, 'GBP',   0, 'completed',  NULL, NULL,     '2026-11-10T09:00:00Z', NULL),
 ('u2', 'a1', 'card',          'Mastercard credit ending 4400', 10000, 'GBP',  70, 'pending', NULL, NULL,     '2026-11-20T07:30:00Z', '2026-11-20T10:00:00Z'),
 ('u3', 'a1', 'card',          'Visa debit ending 2244',      5000, 'GBP',   0, 'failed',     'Your card issuer declined the payment (insufficient funds on source card)', NULL, '2026-11-19T19:00:00Z', NULL),
 ('u4', 'a1', 'card',          'Visa debit ending 1188',     15000, 'GBP',   0, 'reverted',   'Top-up reversed: the source card issuer recalled the payment', NULL, '2026-11-13T12:00:00Z', NULL),
 ('u5', 'a1', 'card',          'Visa debit ending 9911',     30000, 'GBP',   0, 'awaiting_verification', NULL, 'VX4K', '2026-11-20T08:00:00Z', NULL),
 ('u6', 'a1', 'bank_transfer', 'Barclays account ...0093',   50000, 'GBP',   0, 'pending',    NULL, NULL,     '2026-11-20T06:30:00Z', '2026-11-20T16:00:00Z'),
 ('u7', 'a1', 'cheque',        'Cheque deposited at Post Office, London', 25000, 'GBP', 300, 'pending', NULL, NULL, '2026-11-18T11:00:00Z', '2026-11-23T12:00:00Z'),
 ('u8', 'a1', 'cash',          'Cash at PayPoint, London',   10000, 'GBP', 300, 'completed',  NULL, NULL,     '2026-11-08T15:00:00Z', NULL),
 ('u9', 'a3', 'card',          'Visa debit ending 7777',     20000, 'GBP',   0, 'completed',  NULL, NULL,     '2026-11-05T09:00:00Z', NULL);

INSERT INTO auto_top_up_rules VALUES
 ('a1', 1, 5000, 10000, '1188'),   -- when below 50.00, add 100.00
 ('a3', 0, 2000,  5000, '7777');

-- ---------------------------------------------------------------------------
-- Direct debits and other statement charges
-- ---------------------------------------------------------------------------

INSERT INTO direct_debits VALUES
 ('dd1', 'a1', 'British Gas',        6500, 'GBP', 1, 'collected', '2026-11-01T06:00:00Z'),
 ('dd2', 'a1', 'GymFlex Membership', 3999, 'GBP', 0, 'collected', '2026-11-15T06:00:00Z'),   -- not recognised
 ('dd3', 'a3', 'Council Tax',       14200, 'GBP', 1, 'collected', '2026-11-01T06:00:00Z');

INSERT INTO statement_charges VALUES
 ('s1', 'a1', 'Currency exchange fee (Zara Madrid)',        43, 'GBP', 'card_payment_foreign', 'card_payment', 'p9', '2026-11-16T12:30:00Z'),
 ('s2', 'a1', 'Weekend exchange markup (Berlin Cafe)',      19, 'GBP', 'fx_weekend',     'card_payment',   'p10', '2026-11-15T11:00:00Z'),
 ('s3', 'a1', 'ATM fee abroad (Plaza Mayor, Madrid)',      150, 'GBP', 'atm_foreign',    'atm_withdrawal', 'w3', '2026-11-16T10:15:00Z'),
 ('s4', 'a1', 'ATM fee abroad (Times Square, New York)',   150, 'GBP', 'atm_foreign',    'atm_withdrawal', 'w7', '2026-11-20T04:12:00Z'),
 ('s5', 'a2', 'International transfer fee (Maria Garcia)', 500, 'EUR', 'transfer_intl',  'transfer',       't5', '2026-11-19T15:00:00Z'),
 ('s6', 'a1', 'Top-up fee, credit card',                    70, 'GBP', 'top_up_card_intl','top_up',        'u2', '2026-11-20T07:30:00Z'),
 ('s7', 'a1', 'Cheque deposit fee',                        300, 'GBP', 'top_up_cash',    'top_up',         'u7', '2026-11-18T11:00:00Z'),
 ('s8', 'a1', 'Card replacement fee',                      500, 'GBP', 'card_replacement', NULL,           NULL, '2026-10-02T10:00:00Z');  -- "extra charge on statement"

-- ---------------------------------------------------------------------------
-- Refunds, disputes, fraud, identity, tickets
-- ---------------------------------------------------------------------------

INSERT INTO refunds VALUES
 ('r1', 'p13', 5600, 'GBP', 'pending',   '2026-11-12T10:00:00Z', '2026-11-22', NULL),   -- "refund not showing up"
 ('r2', 'p2',  1099, 'GBP', 'completed', '2026-10-20T10:00:00Z', '2026-10-25', '2026-10-24T09:00:00Z');

INSERT INTO disputes VALUES
 ('x1', 'c1', 'card_payment', 'p1', 'wrong_amount', 'resolved', '2026-10-05T10:00:00Z');

INSERT INTO fraud_reports VALUES
 ('f1', 'c2', 'card_payment', 'p14', 'none (customer later recognised the payment)', 'resolved', '2026-11-19T19:00:00Z');

INSERT INTO kyc_checks VALUES
 ('c1', 'verified', NULL, NULL, 'not_required', '2026-01-10T10:00:00Z'),
 ('c2', 'pending',  NULL, 'selfie', 'requested', '2026-11-18T10:00:00Z'),
 ('c3', 'failed',   'Name on passport does not match the account name', 'passport,proof_of_address', 'requested', '2026-11-17T10:00:00Z');

-- ---------------------------------------------------------------------------
-- Intents: one row per BANKING77 label
-- ---------------------------------------------------------------------------

INSERT INTO intents VALUES
 (0,  'activate_my_card', 'action', 1, 'cards,card_deliveries',
      'New cards arrive inactive. Once the card is in your hands you can activate it; it is ready to use straight away.'),
 (1,  'age_limit', 'informational', 0, 'customers',
      'You must be 18 or older to open an account. Customers aged 13 to 17 can have a junior account managed by a parent or guardian.'),
 (2,  'apple_pay_or_google_pay', 'action', 0, 'cards',
      'Physical and virtual Visa and Mastercard cards that are active can be added to Apple Pay or Google Pay. Disposable cards cannot be added.'),
 (3,  'atm_support', 'informational', 0, 'atm_locations',
      'You can use any ATM on the LINK, Visa Plus or Mastercard Cirrus networks. Some independent ATMs are not supported and will decline the card.'),
 (4,  'automatic_top_up', 'action', 1, 'auto_top_up_rules',
      'Automatic top-up adds money from your linked card whenever your balance drops below a threshold you choose. You can turn it on or off or change the amounts at any time.'),
 (5,  'balance_not_updated_after_bank_transfer', 'action', 0, 'transfers,top_ups,accounts',
      'Bank transfers into your account usually arrive within 2 hours, but can take up to 1 working day. Pending incoming transfers are not part of your balance until they complete.'),
 (6,  'balance_not_updated_after_cheque_or_cash_deposit', 'action', 0, 'top_ups,accounts',
      'Cash deposits usually appear within 1 hour. Cheques take up to 5 working days to clear before they are added to your balance.'),
 (7,  'beneficiary_not_allowed', 'action', 0, 'beneficiaries,transfers',
      'Some beneficiaries cannot be paid, for example cryptocurrency exchanges or recipients that failed our checks. The reason is shown on the beneficiary.'),
 (8,  'cancel_transfer', 'action', 1, 'transfers',
      'Transfers can be cancelled while they are still pending. Completed transfers cannot be cancelled; contact the recipient to ask for the money back.'),
 (9,  'card_about_to_expire', 'action', 1, 'cards',
      'We send a replacement card automatically about a month before your card expires. If it has not arrived you can order one; the first replacement is free.'),
 (10, 'card_acceptance', 'informational', 0, 'cards',
      'Your card works anywhere Visa or Mastercard (as printed on the card) is accepted, in shops, online and abroad.'),
 (11, 'card_arrival', 'action', 0, 'card_deliveries',
      'Physical cards are posted within 2 working days and usually arrive 3 to 5 working days after that. You can track the delivery with the carrier.'),
 (12, 'card_delivery_estimate', 'action', 0, 'card_deliveries',
      'Delivery normally takes 3 to 7 working days in the UK and up to 14 days abroad.'),
 (13, 'card_linking', 'action', 1, 'cards',
      'A card you already have can be linked to your account in the app once it is activated. Each card is linked to one account.'),
 (14, 'card_not_working', 'action', 0, 'cards,card_payments',
      'A card can stop working if it is frozen, blocked, expired, not yet activated, or if a limit was reached. Checking the card status and recent declines shows the reason.'),
 (15, 'card_payment_fee_charged', 'action', 0, 'card_payments,statement_charges,fees',
      'Card payments in GBP are free. Payments in another currency have a 0.5% exchange fee, and 1% at weekends.'),
 (16, 'card_payment_not_recognised', 'action', 1, 'card_payments,fraud_reports',
      'If you do not recognise a card payment, we can block the card and open a fraud report. Check first whether the merchant name might differ from the shop name.'),
 (17, 'card_payment_wrong_exchange_rate', 'action', 0, 'card_payments,exchange_rates,fees',
      'Card payments use the exchange rate at the time the merchant settles the payment, plus a 1% markup at weekends when markets are closed.'),
 (18, 'card_swallowed', 'action', 1, 'atm_withdrawals,cards',
      'If an ATM kept your card, block it for safety and order a replacement. Retained cards are destroyed by the ATM operator.'),
 (19, 'cash_withdrawal_charge', 'action', 0, 'atm_withdrawals,statement_charges,fees',
      'The first GBP 200 of ATM withdrawals each month is free; after that there is a 2% fee. Withdrawals abroad also have a GBP 1.50 fee.'),
 (20, 'cash_withdrawal_not_recognised', 'action', 1, 'atm_withdrawals,fraud_reports',
      'If you did not make a cash withdrawal, we can block the card and open a fraud report straight away.'),
 (21, 'change_pin', 'action', 1, 'cards',
      'You can change your PIN in the app; the new PIN works immediately for chip and ATM transactions.'),
 (22, 'compromised_card', 'action', 1, 'cards,fraud_reports',
      'If your card details may be compromised, block the card now and order a replacement. Any payments you do not recognise can be reported as fraud.'),
 (23, 'contactless_not_working', 'action', 1, 'cards,card_payments',
      'Contactless may fail if it is turned off on the card, if the payment is over the GBP 100 contactless limit, or after several contactless payments in a row; inserting the card and entering your PIN resets this.'),
 (24, 'country_support', 'informational', 0, 'customers',
      'Accounts are available to residents of the UK and the European Economic Area. The card can be used worldwide.'),
 (25, 'declined_card_payment', 'action', 0, 'card_payments,cards',
      'A card payment can be declined because of insufficient funds, a limit, a frozen or expired card, or turned-off features such as contactless or online payments.'),
 (26, 'declined_cash_withdrawal', 'action', 0, 'atm_withdrawals,cards,atm_locations',
      'A withdrawal can be declined because of insufficient funds, your daily ATM limit, an unsupported ATM network, or a frozen card.'),
 (27, 'declined_transfer', 'action', 0, 'transfers,beneficiaries',
      'A transfer can be declined if the beneficiary is blocked, the amount is over your limit, or you do not have enough money.'),
 (28, 'direct_debit_payment_not_recognised', 'action', 1, 'direct_debits,disputes',
      'If you do not recognise a direct debit, we can cancel the mandate and raise a claim under the Direct Debit Guarantee for a full refund.'),
 (29, 'disposable_card_limits', 'informational', 0, 'cards,fees',
      'Disposable virtual cards are free and can be created up to 5 times a day. Each one works for a single payment and is then replaced with new details.'),
 (30, 'edit_personal_details', 'action', 1, 'customers',
      'You can update your phone number and address. Changing your legal name requires a new identity check.'),
 (31, 'exchange_charge', 'action', 0, 'statement_charges,fees',
      'Exchanging currency is free up to GBP 1,000 a month on weekdays, then 0.5%. At weekends a 1% markup applies.'),
 (32, 'exchange_rate', 'action', 0, 'exchange_rates',
      'We use the live interbank rate on weekdays. Rates are updated throughout the day.'),
 (33, 'exchange_via_app', 'informational', 0, 'currencies,exchange_rates',
      'You can exchange between currencies in the app instantly. GBP, EUR and USD can be held; other supported currencies can be used for exchange and payments.'),
 (34, 'extra_charge_on_statement', 'action', 0, 'statement_charges,fees',
      'Extra charges on your statement are usually exchange fees, ATM fees, top-up fees or card replacement fees. Each charge shows what it relates to.'),
 (35, 'failed_transfer', 'action', 0, 'transfers',
      'If a transfer fails, the money is returned to your account, usually within 1 working day. The failure reason is shown on the transfer.'),
 (36, 'fiat_currency_support', 'informational', 0, 'currencies',
      'We support 10 currencies: GBP, EUR, USD, CHF, CAD, AUD, SEK, PLN, INR and JPY. Cryptocurrencies are not supported.'),
 (37, 'get_disposable_virtual_card', 'action', 1, 'cards',
      'You can create a disposable virtual card in the app. It is free and its details change after each payment.'),
 (38, 'get_physical_card', 'action', 1, 'cards,card_deliveries',
      'You can order a physical card in the app; it arrives in 3 to 7 working days and needs to be activated.'),
 (39, 'getting_spare_card', 'action', 1, 'cards,card_deliveries,fees',
      'You can order an additional physical card for the same account for GBP 6.00.'),
 (40, 'getting_virtual_card', 'action', 1, 'cards',
      'Virtual cards are free and available instantly in the app for online payments and mobile wallets.'),
 (41, 'lost_or_stolen_card', 'action', 1, 'cards',
      'If your card is lost or stolen, freeze or block it now so nobody can use it, then order a replacement. Freezing can be undone if you find it.'),
 (42, 'lost_or_stolen_phone', 'action', 1, 'devices',
      'If your phone is lost or stolen, we can sign it out by revoking the device, so nobody can access your account from it. Your cards keep working.'),
 (43, 'order_physical_card', 'action', 1, 'cards,card_deliveries',
      'You can order a physical card in the app. The first card is free.'),
 (44, 'passcode_forgotten', 'action', 1, 'customers',
      'If you forgot your app passcode, you can reset it after confirming your identity with your email and date of birth.'),
 (45, 'pending_card_payment', 'action', 0, 'card_payments',
      'Card payments stay pending until the merchant completes them, usually within 1 to 3 days. Hotels and car hire can keep a payment pending for up to 7 days.'),
 (46, 'pending_cash_withdrawal', 'action', 0, 'atm_withdrawals',
      'ATM withdrawals can show as pending for up to 2 working days before they complete.'),
 (47, 'pending_top_up', 'action', 0, 'top_ups',
      'Card top-ups usually complete within minutes but can stay pending for a few hours. Bank transfers can take up to 1 working day.'),
 (48, 'pending_transfer', 'action', 0, 'transfers',
      'UK transfers usually complete within 2 hours; international transfers take 1 to 3 working days. You can cancel a transfer while it is pending.'),
 (49, 'pin_blocked', 'action', 1, 'cards',
      'Your PIN is blocked after 3 wrong attempts. You can unblock it in the app, then use the card at an ATM to reset it.'),
 (50, 'receiving_money', 'action', 0, 'transfers,accounts',
      'To receive money, share your account number and sort code (or IBAN for international payments). Incoming transfers are free.'),
 (51, 'Refund_not_showing_up', 'action', 0, 'refunds,card_payments',
      'Refunds can take up to 5 working days to appear after the merchant issues them. Until then they show as pending.'),
 (52, 'request_refund', 'action', 1, 'refunds,card_payments',
      'Refunds are issued by the merchant. If the merchant will not help, we can open a dispute for you.'),
 (53, 'reverted_card_payment?', 'action', 0, 'card_payments',
      'A reverted payment means the merchant cancelled the authorisation, so the money was never taken and is back in your balance.'),
 (54, 'supported_cards_and_currencies', 'informational', 0, 'currencies,cards',
      'We issue Visa and Mastercard debit cards. You can top up with Visa or Mastercard debit and credit cards and hold GBP, EUR and USD.'),
 (55, 'terminate_account', 'action', 1, 'accounts,transfers,card_payments',
      'You can close your account once the balance is zero and there are no pending payments or transfers. Closing it cancels all cards.'),
 (56, 'top_up_by_bank_transfer_charge', 'action', 0, 'top_ups,fees',
      'Topping up by bank transfer is free.'),
 (57, 'top_up_by_card_charge', 'action', 0, 'top_ups,fees',
      'Top-ups with UK debit cards are free. Credit cards and non-UK cards have a 0.7% fee.'),
 (58, 'top_up_by_cash_or_cheque', 'action', 0, 'top_ups,fees',
      'You can deposit cash at PayPoint or cheques at the Post Office for a GBP 3.00 fee. Cheques take up to 5 working days to clear.'),
 (59, 'top_up_failed', 'action', 0, 'top_ups',
      'A top-up can fail if the source card is declined by its issuer, is not supported, or the top-up is over your limit. The reason is shown on the top-up.'),
 (60, 'top_up_limits', 'action', 0, 'top_up_limits',
      'Card top-ups: up to GBP 3,000 a day and GBP 10,000 a month. Bank transfers: up to GBP 10,000 a day. Cash: up to GBP 1,000 a day.'),
 (61, 'top_up_reverted', 'action', 0, 'top_ups',
      'A top-up is reversed if the source card issuer recalls the payment. The money is removed from your balance and returned to the card.'),
 (62, 'topping_up_by_card', 'action', 1, 'top_ups,fees',
      'You can top up instantly with a Visa or Mastercard debit or credit card. New cards may need a one-time verification code.'),
 (63, 'transaction_charged_twice', 'action', 1, 'card_payments,disputes',
      'If you were charged twice, one charge is often a pending authorisation that disappears. If both completed, we can open a duplicate-charge dispute.'),
 (64, 'transfer_fee_charged', 'action', 0, 'transfers,fees,statement_charges',
      'UK and SEPA transfers are free. International (SWIFT) transfers cost GBP 5.00.'),
 (65, 'transfer_into_account', 'action', 0, 'accounts',
      'To transfer money into your account, use your account number and sort code from your bank. It usually arrives within 2 hours.'),
 (66, 'transfer_not_received_by_recipient', 'action', 0, 'transfers',
      'If a completed transfer has not reached the recipient, check the details used. We can trace the transfer with the receiving bank.'),
 (67, 'transfer_timing', 'informational', 0, 'transfers',
      'UK transfers usually arrive within 2 hours, SEPA transfers within 1 working day, and international transfers within 1 to 3 working days.'),
 (68, 'unable_to_verify_identity', 'action', 0, 'kyc_checks,tickets',
      'If identity verification fails, the reason is shown on the check. Common fixes are a clearer photo, a document that is still valid, or a name that matches your account.'),
 (69, 'verify_my_identity', 'action', 1, 'kyc_checks',
      'To verify your identity you need a valid passport or driving licence and a selfie. Checks usually take a few minutes.'),
 (70, 'verify_source_of_funds', 'action', 1, 'kyc_checks',
      'We sometimes need to know where your money comes from. Payslips, bank statements or a sale contract are accepted.'),
 (71, 'verify_top_up', 'action', 1, 'top_ups',
      'For new top-up cards we put a small charge with a 4-character code on your card statement. Entering the code verifies the card.'),
 (72, 'virtual_card_not_working', 'action', 0, 'cards,card_payments',
      'A virtual card can stop working if it is frozen, expired, or used for an in-person payment without a mobile wallet.'),
 (73, 'visa_or_mastercard', 'informational', 0, 'cards',
      'We issue both Visa and Mastercard cards. The network is shown on each card.'),
 (74, 'why_verify_identity', 'informational', 0, 'kyc_checks',
      'Financial regulations require us to verify the identity of every customer to prevent fraud and money laundering.'),
 (75, 'wrong_amount_of_cash_received', 'action', 1, 'atm_withdrawals,disputes',
      'If the ATM gave you less cash than requested, we can raise a claim with the ATM operator. Refunds usually take up to 10 working days.'),
 (76, 'wrong_exchange_rate_for_cash_withdrawal', 'action', 0, 'atm_withdrawals,exchange_rates,fees',
      'ATM withdrawals in another currency use our exchange rate at the time of the withdrawal, plus a 1% markup at weekends. Some ATMs offer their own conversion; choosing to be charged in the local currency avoids it.');

-- Tickets come last because they reference intents.
INSERT INTO tickets VALUES
 ('k1', 'c1', 'card_arrival',              'Spare card not arrived yet',  'resolved',  '2026-11-05T10:00:00Z'),
 ('k2', 'c3', 'unable_to_verify_identity', 'Cannot pass identity check',  'escalated', '2026-11-17T11:00:00Z');
