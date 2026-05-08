### podman
# Použijeme Python 3.14 image podle zadání projektu.
FROM python:3.14-slim AS base

# Sdílený základ s Node.js pro stupně, které ho potřebují (check, build-test).
FROM base AS base-node

RUN apt-get update && apt-get install -y bash curl build-essential libxml2-dev libxslt1-dev pkg-config zlib1g-dev \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*
    
# ==========================================
# STUPEŇ: check
# ==========================================
# Slouží k lintování, formátování a kontrole typů nad připojenými volume.
# Vstupní bod je bash; adresáře /src/int a /src/tester jsou připojeny jako bind mount z hostitele.
FROM base-node AS check

# Zkopírujeme si konfigurace závislostí. Potřebujeme nainstalovat nejen samotné analytické nástroje
# (Ruff, Mypy), ale i produkční závislosti (Pydantic apod.), aby Mypy mohlo správně kontrolovat typy aplikací.
WORKDIR /tmp/deps
COPY int/requirements*.txt ./int/
COPY tester/package*.json ./tester/

# Instalace všech produkčních i vývojářských závislostí
RUN pip install --no-cache-dir -r int/requirements.txt -r int/requirements-dev.txt \
    && cp tester/package*.json / \
    && cd / && npm install

ENV PATH="/node_modules/.bin:${PATH}"
ENV NODE_PATH="/node_modules"

RUN mkdir -p /src \
    && printf '#!/usr/bin/env bash\n/usr/local/bin/ruff "$@"\n' > /src/ruff \
    && printf '#!/usr/bin/env bash\n/usr/local/bin/mypy "$@"\n' > /src/mypy \
    && printf '#!/usr/bin/env bash\nexport NODE_PATH=/node_modules\n/node_modules/.bin/eslint --config /src/tester/eslint.config.mjs "$@"\n' > /src/eslint \
    && printf '#!/usr/bin/env bash\nexport NODE_PATH=/node_modules\n/node_modules/.bin/prettier "$@"\n' > /src/prettier \
    && chmod +x /src/ruff /src/mypy /src/eslint /src/prettier

WORKDIR /src

# Vstupním bodem je bash — nástroje budou spouštěny z připojených adresářů.
ENTRYPOINT ["/bin/bash"]


# ==========================================
# STUPEŇ: runtime
# ==========================================
# Produkční image obsahující výhradně interpret a jeho striktní běhové závislosti bez dev tools.
FROM base AS runtime
WORKDIR /app

# Instalace produkčních závislostí pro interpret
COPY int/requirements.txt ./int-requirements.txt
RUN pip install --no-cache-dir -r int-requirements.txt

# Zkopírování samotných zdrojových kódů interpretu do kontejneru
COPY int/src /app/int/src

# Vstupní bod obrazu interpretu
ENTRYPOINT ["python3", "/app/int/src/solint.py"]


# ==========================================
# STUPEŇ: build-test
# ==========================================
# Přeloží TypeScript zdrojový kód testovacího nástroje.
FROM base-node AS build-test

# Instalace závislostí pro tester
COPY tester/package*.json /app/tester/
WORKDIR /app/tester
RUN npm install

# Zkopírování zdrojových kódů testeru a kompilace
COPY tester/src /app/tester/src
COPY tester/tsconfig.json /app/tester/
RUN npm run build


# ==========================================
# STUPEŇ: test
# ==========================================
# Vychází z runtime (obsahuje interpret potřebný pro spouštění testů)
# a přidává přeložený testovací nástroj.
FROM runtime AS test
# Instalace Node.js potřebného pro spuštění přeloženého testeru
RUN apt-get update && apt-get install -y curl build-essential libxml2-dev libxslt1-dev pkg-config zlib1g-dev \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Pomocný nástroj sol2xml a jeho závislosti
COPY tester/sol2xml /app/sol2xml
RUN pip install --no-cache-dir -r /app/sol2xml/requirements.txt

# Instalace pouze produkčních npm závislostí pro tester (bez dev závislostí)
COPY tester/package*.json /app/tester/
WORKDIR /app/tester
RUN npm install --omit=dev

# Kopírování přeloženého kódu ze stupně build-test
COPY --from=build-test /app/tester/dist /app/tester/dist

# Vstupní bod testovacího nástroje
ENTRYPOINT ["node", "/app/tester/dist/tester.js"]