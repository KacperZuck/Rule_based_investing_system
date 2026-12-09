-- Typy u�ytkownik�w
INSERT INTO UserType ([type]) VALUES ('BASIC'), ('ADMIN');

-- Instrumenty gie�dowe
INSERT INTO Instrument (ticker, [name]) VALUES 
('QQQ', 'Invesco QQQ Trust (NASDAQ-100 ETF)'),
('MSFT', 'Microsoft Corp.'),
('NVO', 'Novo Nordisk A/S (ADR)');

-- Interwa�y czasowe
/*
INSERT INTO TimeFrame ([name], code) VALUES 
('1 Minute', '1m'),
('5 Minute', '5m'),
('15 Minute', '15m'),
('1 Hour', '1h'),
('4 Hour', '4h'),
('1 Day', '1d'),
('1 Week', '1w'),
('1 Month', '1mt'),
('1 Year', '1y');
*/

-- Typy logiki generowania sygna��w
INSERT INTO Logic ([type]) VALUES ('THRESHOLD'), ('CROSSOVER'), ('POSITION');

-- �r�d�a danych dla wska�nik�w
INSERT INTO Source ([type]) VALUES ('CLOSE'), ('HIGH'), ('HLC'), ('OHLC'), ('ALL');

-- Kody/Klasy wska�nik�w (mapowanie na skrypty Pythona)
INSERT INTO Code (code, [name], has_fixed_bounds, [min], [max]) VALUES 
('SMA', 'Simple Moving Average', 0, NULL, NULL), 
('EMA', 'Exponential Moving Average', 0, NULL, NULL), 
('RSI', 'Relative Strength Index', 1, 0, 100),
('MACD', 'Moving Average Convergence Divergence', 1, NULL, NULL),
('ADX', 'Average Directional Index', 1, 0, 100),
('STOCH', 'Stochastic Oscillator', 1, 0, 100),
('ATR', 'Average True Range', 0, NULL, NULL),
('ROC', 'Rate of Change', 0, NULL, NULL),
('William_pR', 'Williams %R', 1, -100, 0),
('ULT', 'Ultimate Oscillator', 1, 0, 100),
('MFI', 'Money Flow Index', 1, 0, 100),
('TRIX', 'TRIX Oscillator', 0, NULL, NULL),
('BOP', 'Balance of Power', 1, -1.0, 1.0),
('BB', 'Bollinger Bands', 0, NULL, NULL);

-- DODSC LOGIKE 
INSERT INTO Indicator (id_source, id_code) VALUES 
(1, 1),  -- SMA (Source: CLOSE, Code: SMA)
(1, 2),  -- EMA (Source: CLOSE, Code: EMA)
(1, 3),  -- RSI (Source: CLOSE, Code: RSI)
(1, 4),  -- MACD (Source: CLOSE, Code: MACD)
(2, 5),  -- ADX (Source: OHLC, Code: ADX)
(2, 6),  -- STOCH (Source: OHLC, Code: STOCH)
(2, 7),  -- ATR (Source: OHLC, Code: ATR)
(1, 8),  -- ROC (Source: CLOSE, Code: ROC)
(2, 9),  -- William_pR (Source: OHLC, Code: William_pR)
(2, 10), -- ULT (Source: OHLC, Code: ULT)
(5, 11), -- MFI (Source: ALL, Code: MFI)
(1, 12), -- TRIX (Source: CLOSE, Code: TRIX)
(2, 13), -- BOP (Source: OHLC, Code: BOP)
(1, 14), -- BB (Source: CLOSE, Code: BB)
(1, 2),  -- EMA - 50
(1, 2),  -- EMA - 200
(1, 14); -- BB  1.5x 

-- ============================================================================
-- �ADOWANIE TABELI: IndicatorParameter (Parametry ze s�ownika)
-- ============================================================================

-- 1. SMA (N)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (1, 'N', 'int', 20);

-- 2. EMA (N)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (2, 'N', 'int', 9);

-- 3. RSI (N)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (3, 'N', 'int', 14);

-- 4. MACD (fast_ema, slow_ema, signal)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES 
(4, 'fast_ema', 'int', 12),
(4, 'slow_ema', 'int', 26),
(4, 'signal', 'int', 9);

-- 5. ADX (N)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (5, 'N', 'int', 14);

-- 6. STOCH (K, D, smooth)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES 
(6, 'K', 'int', 14),
(6, 'D', 'int', 3),
(6, 'smooth', 'int', 3);

-- 7. ATR (Brak parametr�w w Twojej mapie - zostawiamy puste lub domy�lny okres 14)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (7, 'N', 'int', 14);

-- 8. ROC (Brak parametr�w w Twojej mapie - domy�lny okres 10 z definicji YAML)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (8, 'N', 'int', 10);

-- 9. William_pR (Domy�lny okres 14)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (9, 'N', 'int', 14);

-- 10. ULT (p1, p2, p3 - z Twoich poprzednich ustawie� YAML [7, 14, 28])
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES 
(10, 'p1', 'int', 7),
(10, 'p2', 'int', 14),
(10, 'p3', 'int', 28);

-- 11. MFI (period)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (11, 'period', 'int', 14);

-- 12. TRIX (Domy�lny okres 18 z definicji YAML)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (12, 'N', 'int', 18);

-- 13. BOP (Domy�lny okres 14 z definicji YAML)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (13, 'N', 'int', 14);

-- 14. BB (N, K)
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES 
(14, 'N', 'int', 20),
(14, 'K', 'float', 2.0); -- Przechowywane jako INT (warto��: 2)

-- EMA
INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (15, 'N', 'int', 50);

INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES (16, 'N', 'int', 200);


INSERT INTO IndicatorParameter (id_indicator, [name], [type], [value])
VALUES 
(17, 'N', 'int', 20),
(17, 'K', 'float', 1.5);

PRINT 'Wszystkie wska�niki (1-14) wraz z ich parametrami zosta�y za�adowane statycznie!';

SELECT TOP (10) [type] FROM UserType;
SELECT TOP (10) ticker, [name] FROM Instrument;
--SELECT TOP (10) code, [name] FROM TimeFrame;
SELECT TOP (10) [type] FROM Logic;
SELECT TOP (10) [type] FROM Source;
SELECT TOP (10) code, [name], has_fixed_bounds, [min], [max] FROM Code;

-- ============================================================================
-- PODGL�D SKONFIGUROWANYCH WSKA�NIK�W I ICH PARAMETR�W (14 POZYCJI)
-- ============================================================================

