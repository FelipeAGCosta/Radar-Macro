CREATE TABLE staging.serie (
    codigo        integer PRIMARY KEY,
    nome          text NOT NULL,
    unidade       text NOT NULL,
    periodicidade text NOT NULL CHECK (periodicidade IN ('diária', 'mensal'))
);

CREATE TABLE staging.valor_serie (
    serie_codigo integer     NOT NULL REFERENCES staging.serie (codigo),
    data         date        NOT NULL,
    valor        numeric     NOT NULL,
    carregado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (serie_codigo, data)
);
