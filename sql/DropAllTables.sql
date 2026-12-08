-- ============================================================================
-- 1. USUWANIE TABEL ZALE¯NYCH (NAJWY¯SZY POZIOM ZALE¯NOŒCI / "DZIECI")
-- ============================================================================

DROP TABLE IF EXISTS [Transaction];
DROP TABLE IF EXISTS [SignalConfig];
DROP TABLE IF EXISTS [IndicatorParameter];
DROP TABLE IF EXISTS [StrategySignal];
DROP TABLE IF EXISTS [Wallet];
DROP TABLE IF EXISTS [Candle];

-- ============================================================================
-- 2. USUWANIE TABEL ŒRODKOWEGO POZIOMU
-- ============================================================================

DROP TABLE IF EXISTS [Assets];
DROP TABLE IF EXISTS [Indicator];
DROP TABLE IF EXISTS [User];

-- ============================================================================
-- 3. USUWANIE TABEL G£ÓWNYCH I S£OWNIKÓW (BRAK KLUCZY OBCYCH / "RODZICE")
-- ============================================================================

DROP TABLE IF EXISTS [Strategy];
DROP TABLE IF EXISTS [Instrument];
DROP TABLE IF EXISTS [Logic];
DROP TABLE IF EXISTS [Source];
DROP TABLE IF EXISTS [Code];
DROP TABLE IF EXISTS [UserType];
