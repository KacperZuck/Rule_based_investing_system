
DROP TABLE IF EXISTS #CandleStaging;
CREATE TABLE #CandleStaging (
    DataRaw VARCHAR(50),
    OtwarcieRaw VARCHAR(50),
    NajwyzszyRaw VARCHAR(50),
    NajnizszyRaw VARCHAR(50),
    ZamkniecieRaw VARCHAR(50),
    WolumenRaw VARCHAR(50)
);

BULK INSERT #CandleStaging
FROM 'C:\Users\zucek\PycharmProjects\Inzynierka\Data\ndaq_us_d.csv'
WITH (
    FIRSTROW = 2,          -- Pomijamy pierwszy wiersz (nag��wki: Reposietories, Otwarcie itd.)
    FIELDTERMINATOR = ',', -- Separator kolumn (je�li w pliku masz �redniki, zmie� na ';')
    ROWTERMINATOR = '\n',  -- Znak ko�ca linii (w Windowsie czasem wymagane jest '\r\n')
    CODEPAGE = '65001'     -- Kodowanie UTF-8, aby poprawnie obs�u�y� polskie znaki w nag��wkach
);

DECLARE @instrumentID INT;
SELECT @instrumentID = id_instrument FROM Instrument WHERE ticker = 'NDAQ'; -- 

INSERT INTO Candle (id_instrument, time_stamp, [open], [high], [low], [close], [volume])
SELECT 
    @instrumentID,
    CAST(TRY_PARSE(TRIM(DataRaw) AS DATE USING 'en-US') AS DATETIMEOFFSET),
    CAST(TRIM(OtwarcieRaw) AS NUMERIC(12,4)),
    CAST(TRIM(NajwyzszyRaw) AS NUMERIC(12,4)),
    CAST(TRIM(NajnizszyRaw) AS NUMERIC(12,4)),
    CAST(TRIM(ZamkniecieRaw) AS NUMERIC(12,4)),
    CAST(ROUND(CAST(TRIM(WolumenRaw) AS FLOAT), 0) AS BIGINT)
FROM #CandleStaging
WHERE TRY_PARSE(TRIM(DataRaw) AS DATE USING 'en-US') IS NOT NULL;

IF EXISTS (SELECT 1 FROM #CandleStaging WHERE TRY_PARSE(TRIM(DataRaw) AS DATE USING 'en-US') IS NULL)
BEGIN
    PRINT 'UWAGA: Znaleziono wiersze z niepoprawnym formatem daty:';
    SELECT TOP (5) DataRaw AS [B��dna_Warto��_W_Pliku] 
    FROM #CandleStaging 
    WHERE TRY_PARSE(TRIM(DataRaw) AS DATE USING 'en-US') IS NULL;
END
ELSE
BEGIN
    PRINT 'Sukces, Wszystkie wiersze zosta�y pomy�lnie skonwertowane i zaimportowane.';
END

DROP TABLE #CandleStaging;