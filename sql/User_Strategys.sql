
INSERT INTO [User] (id_usertype, [name], email, [password]) VALUES 
(1, 'admin', 'admin@admin.com', 'admin'),
(2, 'user1', 'user@user.com', 'user');

INSERT INTO Wallet (id_user, balance) VALUES
(1, 1000.0000),
(2, 1000.0000);



-- STRATEGIIE - basic, mopowanie wskaŸników
INSERT INTO Strategy ( [name], [public], thresholdBuy, thresholdSell) -- id_timeframe
VALUES
('RSI', 1, 0.8, 0.8),
('EMA', 1, 0.8, 0.8),
('MFI', 1, 0.8, 0.8),
('MACD', 1, 0.8, 0.8);


--INSERT INTO Logic ([type]) VALUES ('THRESHOLD'), ('CROSSOVER'), ('POSITION');

-- STRATEGIA 1: RSI (id_strategy = 1)
-- U¿ywa wskaŸnika RSI (id_indicator = 3) i logiki THRESHOLD. Granice: low=30, high=70
INSERT INTO SignalConfig (id_strategy, id_indicator, id_logic, thresholdLow, thresholdHigh) VALUES 
(1, 3, 1, 20.00, 80.00);

-- STRATEGIA 2: EMA (id_strategy = 2)
-- G³ówny wskaŸnik: EMA[9] (id_indicator = 2)
-- Cel przeciêcia (target_indicator_id): SMA[20] -> W Twojej tabeli Indicator SMA ma ID = 1
INSERT INTO SignalConfig (id_strategy, id_indicator, id_logic, targetIndicatorId) VALUES 
(2, 2, 2, 1); -- 1 to id_indicator wskazuj¹cy na SMA

-- STRATEGIA 3: MFI (id_strategy = 3)
-- U¿ywa wskaŸnika MFI (id_indicator = 11) i logiki THRESHOLD. Granice: low=20, high=80
INSERT INTO SignalConfig (id_strategy, id_indicator, id_logic, thresholdLow, thresholdHigh) VALUES 
(3, 11, 1, 35.00, 70.00);

-- STRATEGIA 4: MACD (id_strategy = 4)
-- G³ówny wskaŸnik: MACD (id_indicator = 4)
-- Cel przeciêcia (target_indicator_id): Linia sygna³owa EMA[9] (id_indicator = 2)
INSERT INTO SignalConfig (id_strategy, id_indicator, id_logic, thresholdLow, thresholdHigh) VALUES 
(4, 4, 1, 0.0, 0.0);


-- STRATEGIE - skomplikowane

INSERT INTO Strategy ([name], [public], thresholdBuy, thresholdSell) 
VALUES ('Trend and Momentum Confluence', 1, 1.0, 1.0);
-- UWAGA: Jeœli masz IDENTITY(1,1) na id_strategy, usuñ 'id_strategy' z INSERT i VALUES wy¿ej!

INSERT INTO SignalConfig (id_strategy, id_indicator, id_logic, thresholdLow, thresholdHigh, targetIndicatorId) 
VALUES 
-- 1. SMA (id=1) przecina EMA (id=2) - Logika CROSSOVER (2)
(5, 15, 2, NULL, NULL, 16),

-- 2. RSI (id=3) nie jest przegrzane, byki maj¹ miejsce - Logika THRESHOLD (1), przedzia³ 30-70
--(5, 3, 1, 52.0, 48.0, NULL),

-- 3. MACD (id=4) roœnie (powy¿ej zera) -> Logika THRESHOLD (1)
(5, 4, 1, 0.0, 0.0, NULL);

INSERT INTO Strategy ([name], [public], thresholdBuy, thresholdSell) 
VALUES ('Bollinger Breakout', 1, 1.0, 1.0);

INSERT INTO SignalConfig (id_strategy, id_indicator, id_logic, thresholdLow, thresholdHigh, targetIndicatorId) 
VALUES 
-- 1. Bollinger Bands (id=14) - Przeciêcie z cen¹ (CROSSOVER, target = NULL oznacza cenê) -- CZY NA PEWNO ??
(6, 17, 2, NULL, NULL, NULL),

-- 2. ADX (id=5) - Filtr si³y trendu. ADX > 25 oznacza, ¿e rynek faktycznie jest w silnym trendzie, a nie konsolidacji - THRESHOLD (1)
(6, 5, 1, 20.0, 30.0, NULL),

-- 3. RSI (id=3) - Potwierdzenie kierunku (przewaga kupuj¹cych, RSI > 50) - THRESHOLD (1)
(6, 3, 1, 35.0, 60.0, NULL)

-- 4. MACD (id=4) - Zgodnoœæ z Momentum (powy¿ej zera) - THRESHOLD (1)
--(6, 4, 1, 0.0, 0.0, NULL)
PRINT 'Strategie zosta³y pomyœlnie zaimplementowane'
