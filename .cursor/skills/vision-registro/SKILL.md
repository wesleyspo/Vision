---
name: vision-registro
description: Grava e consulta eventos de passagem no SQLite local. Usar ao mexer em banco, evento, passagem, consulta ou data/db.
---

Depende do cruzamento de linha (`vision.zones.linha.Cruzamento`). Destrava indicadores. A foto é o caminho do PNG já borrado.

Não reabrir o radar nem o escopo. O contrato está em [docs/AGORA.md](../../../docs/AGORA.md).

- Arquivo: `data/db/vision.sqlite`, configurado em `config/aplicacao.yaml` (`banco`). Fora do git.
- Código: `src/vision/storage/registro.py`. `sqlite3` da biblioteca padrão, WAL, um escritor.
- A cópia espacial fica em `src/vision/storage/espacial.py`. PostgreSQL deste projeto, `127.0.0.1:5434`, com PostGIS. A senha está em `data/db/pg/senha`.
- Não usar o PostgreSQL das portas 5432 e 5433.
- Sexo e faixa etária nascem `indefinido`. `foto` é o caminho relativo em `data/snapshots/`, ou nula. Este módulo não recebe a imagem. O PNG, quando existe, leva o GeoJSON cifrado; quem grava isso é `storage/foto.py`.
- Grupo, velocidade, parada e a nota entram pelos módulos de grupo e de perfil.
- Hora gravada em UTC. A tela usa `America/Sao_Paulo`.
- Teste sem modelo: `tests/test_fase2.py`, classe `TestRegistro`.
