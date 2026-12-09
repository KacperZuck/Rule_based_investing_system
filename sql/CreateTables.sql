-- ============================================================================
-- 1. S�OWNIKI BAZOWE
-- ============================================================================

CREATE TABLE UserType (
    id_usertype INT IDENTITY(1,1) PRIMARY KEY,
    [type] VARCHAR(50) NOT NULL
);

CREATE TABLE Instrument (
    id_instrument INT IDENTITY(1,1) PRIMARY KEY,
    ticker VARCHAR(10) NOT NULL UNIQUE,
    [name] VARCHAR(100) NOT NULL
);
/*
CREATE TABLE TimeFrame (
    id_timeframe INT IDENTITY(1,1) PRIMARY KEY,
    [name] VARCHAR(50) NOT NULL,
    code VARCHAR(10) NOT NULL UNIQUE
);
*/
CREATE TABLE Logic (
    id_logic INT IDENTITY(1,1) PRIMARY KEY,
    [type] VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Source (
    id_source INT IDENTITY(1,1) PRIMARY KEY,
    [type] VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Code (
    id_code INT IDENTITY(1,1) PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    [name] VARCHAR(100),
    has_fixed_bounds BIT DEFAULT 1,
    [min] FLOAT NULL,
    [max] FLOAT NULL
);

-- ============================================================================
-- 2. U�YTKOWNICY I SERIE CZASOWE
-- ============================================================================

CREATE TABLE [User] (
    id_user INT IDENTITY(1,1) PRIMARY KEY,
    id_usertype INT NOT NULL,
    [name] VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    [password] VARCHAR(255) NOT NULL,
    CONSTRAINT FK_User_UserType FOREIGN KEY (id_usertype) REFERENCES UserType(id_usertype)
);

CREATE TABLE Candle (
    id_candle BIGINT IDENTITY(1,1) PRIMARY KEY,
    id_instrument INT NOT NULL,
  --  id_timeframe INT NOT NULL,
    time_stamp DATETIMEOFFSET NOT NULL,
    [open] NUMERIC(14, 4) NOT NULL,
    [high] NUMERIC(14, 4) NOT NULL,
    [low] NUMERIC(14, 4) NOT NULL,
    [close] NUMERIC(14, 4) NOT NULL,
    volume BIGINT NOT NULL,
    CONSTRAINT FK_Candle_Instrument FOREIGN KEY (id_instrument) REFERENCES Instrument(id_instrument) ON DELETE CASCADE,
    --CONSTRAINT FK_Candle_TimeFrame FOREIGN KEY (id_timeframe) REFERENCES TimeFrame(id_timeframe)
);

CREATE TABLE Wallet (
    id_wallet INT IDENTITY(1,1) PRIMARY KEY,
    id_user INT NOT NULL,
    balance NUMERIC(18,4) NOT NULL DEFAULT 0.0,

    CONSTRAINT FK_Wallet_User FOREIGN KEY (id_user) REFERENCES [User](id_user) ON DELETE CASCADE
);
-- ============================================================================
-- WARSTWA STRATEGII I REJESTRU SYGNA��W (Wersja zoptymalizowana bez p�tli)
-- ============================================================================

CREATE TABLE Strategy (
    id_strategy INT IDENTITY(1,1) PRIMARY KEY,
   -- id_timeframe INT NOT NULL,
    [name] VARCHAR(100) NOT NULL, -- usuwam unique
    [public] BIT DEFAULT 0,
    thresholdBuy FLOAT NULL,
    thresholdSell FLOAT NULL
    --CONSTRAINT FK_Strategy_TimeFrame FOREIGN KEY (id_timeframe) REFERENCES TimeFrame(id_timeframe)
);

-- ============================================================================
-- 1. TABELA POZYCJI (RODZIC) - Reprezentuje unikaln� pozycj� w portfelu
-- ============================================================================
CREATE TABLE Assets (
    id_assets INT IDENTITY(1,1) PRIMARY KEY,
    id_user INT NOT NULL,
    id_instrument INT NOT NULL,
    id_strategy INT NULL, -- NULL, je�li pozycja jest manualna (bez bota)
    allocatedBalance NUMERIC(14,4) NOT NULL DEFAULT 0.0000,

    active BIT DEFAULT 1 NOT NULL, 
    quantity NUMERIC(14, 4) NOT NULL DEFAULT 0.0000,        -- Stan posiadania (wyliczany z transakcji)
    averagePrice NUMERIC(14, 4) NOT NULL DEFAULT 0.0000, -- �rednia cena zakupu
    
    -- Zapobiega zdublowaniu pozycji: u�ytkownik ma tylko JEDN� aktywn� pozycj� na dany instrument w danej strategii  !!!!!
    CONSTRAINT UQ_User_Instrument_Strategy UNIQUE (id_user, id_instrument, id_strategy),

    CONSTRAINT FK_Assets_User FOREIGN KEY (id_user) REFERENCES [User](id_user) ON DELETE CASCADE,
    CONSTRAINT FK_Assets_Instrument FOREIGN KEY (id_instrument) REFERENCES Instrument(id_instrument) ON DELETE CASCADE,
    CONSTRAINT FK_Assets_Strategy FOREIGN KEY (id_strategy) REFERENCES Strategy(id_strategy) ON DELETE SET NULL
);

-- ============================================================================
-- 2. TABELA TRANSAKCJI (DZIECKO) - Rejestruje ruchy na danej pozycji
-- ============================================================================
CREATE TABLE [Transaction] (
    id_transaction BIGINT IDENTITY(1,1) PRIMARY KEY,
    id_assets INT NOT NULL, -- <--- KLUCZOWE POWI�ZANIE! Transakcja nale�y do konkretnego aktywa w portfelu
    
    transactionType VARCHAR(10) NOT NULL, -- 'BUY' lub 'SELL'
    quantity NUMERIC(14, 4) NOT NULL,      -- Ile sztuk kupili�my/sprzedali�my w tej transakcji
    price NUMERIC(14, 4) NOT NULL,         -- Cena transakcji
    totalValue NUMERIC(14, 4) NOT NULL,   -- quantity * price
    pnl NUMERIC(14, 4) NULL,               -- Wype�niane tylko przy 'SELL' (zysk/strata z tego konkretnego ruchu)
    [timestamp] DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    
    -- Transakcja jest powi�zana wy��cznie z pozycj� w Assets. 
    -- Usuni�cie pozycji (np. reset konta) kaskadowo usuwa histori� jej transakcji.
    CONSTRAINT FK_Transaction_Assets FOREIGN KEY (id_assets) REFERENCES Assets(id_assets) ON DELETE CASCADE
);

CREATE TABLE StrategySignal (
    id_strategysignal BIGINT IDENTITY(1,1) PRIMARY KEY,
    id_strategy INT NOT NULL UNIQUE,
    id_instrument INT NOT NULL,
    [timestamp] DATETIMEOFFSET NOT NULL, -- Dok�adny czas ticku gie�dowego
    [value] INT NOT NULL,                -- Wynik ko�cowy: 1 (BUY), -1 (SELL)
    CONSTRAINT FK_StrategySignal_Strategy FOREIGN KEY (id_strategy) REFERENCES Strategy(id_strategy) ON DELETE CASCADE,
    CONSTRAINT FK_StrategySignal_Instrument FOREIGN KEY (id_instrument) REFERENCES Instrument(id_instrument) ON DELETE CASCADE -- Teraz CASCADE dzia�a bezpiecznie!
);

-- ============================================================================
-- 5. WSKA�NIKI I LOGIKA SYGNA��W (LEVEL 5)
-- ============================================================================

CREATE TABLE Indicator (
    id_indicator INT IDENTITY(1,1) PRIMARY KEY,
    id_source INT NOT NULL,
    id_code INT NOT NULL,
    CONSTRAINT FK_Indicator_Source FOREIGN KEY (id_source) REFERENCES Source(id_source),
    CONSTRAINT FK_Indicator_Code FOREIGN KEY (id_code) REFERENCES Code(id_code)
);

CREATE TABLE IndicatorParameter (
    id_parameter INT IDENTITY(1,1) PRIMARY KEY,
    id_indicator INT NOT NULL,
    [name] VARCHAR(50) NOT NULL,
    [type] VARCHAR(20),
    [value] FLOAT NOT NULL,
    CONSTRAINT FK_IndicatorParameter_Indicator FOREIGN KEY (id_indicator) REFERENCES Indicator(id_indicator) ON DELETE CASCADE
);

CREATE TABLE SignalConfig (
    id_signalconfig INT IDENTITY(1,1) PRIMARY KEY,
    id_strategy INT NOT NULL,
    id_indicator INT NOT NULL, -- G��wny wska�nik (np. RSI, EMA 9)
    id_logic INT NOT NULL,     -- Typ logiki (THRESHOLD, CROSSOVER)
    
    -- Parametry dla logiki typu THRESHOLD (np. RSI < 30, RSI > 70)
    thresholdLow NUMERIC(12, 4) NULL,
    thresholdHigh NUMERIC(12, 4) NULL,
    
    -- Parametry dla logiki typu CROSSOVER (np. EMA[9] przecina SMA[20])
    -- Cel przeci�cia mo�e by� INNYM wska�nikiem (Klucz Obcy!) LUB sta�� warto�ci� rynkow�
    targetIndicatorId INT NULL, 
    --targetPriceField VARCHAR(20) NULL, -- np. 'CLOSE', 'OPEN' (je�li przecina cen�)
    --target_constant NUMERIC(12, 4) NULL,  -- np. poziom 0 dla MACD Histogramu
    
    CONSTRAINT FK_SignalConfig_Strategy FOREIGN KEY (id_strategy) REFERENCES Strategy(id_strategy) ON DELETE CASCADE,
    CONSTRAINT FK_SignalConfig_Indicator FOREIGN KEY (id_indicator) REFERENCES Indicator(id_indicator),
    CONSTRAINT FK_SignalConfig_Logic FOREIGN KEY (id_logic) REFERENCES Logic(id_logic),
    
    -- Klucz obcy gwarantuj�cy, �e target_indicator_id musi fizycznie istnie� w bazie!
    CONSTRAINT FK_SignalConfig_Indicator_Target FOREIGN KEY (targetIndicatorId) REFERENCES Indicator(id_indicator)
);

/*
CREATE TABLE SignalParams (
    id_signalparams INT IDENTITY(1,1) PRIMARY KEY,
    id_signalconfig INT NOT NULL,
    [low] INT NULL,
    [high] INT NULL,
    [target] VARCHAR(50) NULL,
    CONSTRAINT FK_Signalparams_SignalConfig FOREIGN KEY (id_signalconfig) REFERENCES SignalConfig(id_signalconfig) ON DELETE CASCADE
);
*/
-- ============================================================================
-- 6. INDEKSY PERFORMANSOWE
-- ============================================================================
CREATE INDEX idx_candle_lookup ON Candle(id_instrument, time_stamp); -- id_timeframe
CREATE INDEX idx_strategy_signals ON StrategySignal(id_strategy, id_instrument, timestamp);
CREATE INDEX idx_transaction_lookup ON [Transaction](id_assets, [timestamp]);
