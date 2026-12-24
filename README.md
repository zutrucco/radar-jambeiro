# Radar Jambeiro

Raio-X dos eleitos de Jambeiro-SP, feito só com dados públicos da Câmara e da Prefeitura.
Projeto independente e apartidário, inspirado no [Radar PTlândia](https://radarptlandia.org/), de Gabriel Damasceno.

- `site/` página publicada (GitHub Pages) e `dados.json` gerado pelo robô.
- `scripts/` coleta (`fetch.py`, `props.py`), leitura (`atas.py`, `props_parse.py`), consolidação (`build_data.py`) e porta de segurança (`validate.py`).
- `raw/` textos já lidos das atas e dos pedidos (cache; os PDFs não são guardados).
- `.github/workflows/atualizar.yml` roda toda segunda às 03:17 (Brasília). Se a coleta vier incompleta ou estranha, a validação rejeita e o site fica com a última versão boa.

Valores fixos que não vêm da coleta (precisam de atualização manual em `scripts/build_data.py`): subsídios (Leis 2.221/2026 e 2.135/2024), orçamento (LOA 2026 e PL 49/2026), prefeito e vice, população (Censo 2022).

## Radar Jacareí

`jacarei/index.html` é a página publicada (servida pelo Worker `radar-jacarei` direto da branch `main`). `scripts/jacarei.py`, rodado por `.github/workflows/jacarei.yml` toda segunda, acrescenta sessões, pedidos e votações novas e atualiza as despesas. O que não passa na conferência fica de fora e aparece como aviso no log. Se uma etapa falhar, a execução fica vermelha e aquela parte mantém a versão anterior.
