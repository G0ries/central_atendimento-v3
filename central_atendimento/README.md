# Central de Atendimento

Selecione a **equipe de hoje**, escolha o modo de abertura, confira a distribuição e clique em **INICIAR ATENDIMENTO**.
A divisão das empresas depende de quem está trabalhando.

## Como executar

Precisa do Python 3.10 ou mais novo (no Windows, marque "Add Python to PATH" na instalação).

**Windows:** extraia o zip e dê dois cliques em `iniciar.bat`. Na primeira vez ele cria o ambiente e baixa o PySide6 (precisa de internet).

**Linux / macOS:**

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python main.py

## Primeiros passos

Na primeira execução o app cria três equipes, com Eduardo, Alexandre, Sérgio e 23 empresas **sem links**.

1. Em **Empresas**, edite cada uma e informe os links (as sem link aparecem marcadas).
2. Faça login uma vez em cada sistema no Chrome. O app reaproveita a sessão do navegador.
3. Em **Equipe de hoje**, selecione quem está trabalhando e inicie.

Atalhos: `Ctrl+Enter` inicia; `Ctrl+1` a `Ctrl+6` trocam de tela.

## Como funcionam as equipes

- Cada configuração em **Gerenciar equipes** tem nome, participantes e a divisão entre eles.
- A seleção do dia precisa ter exatamente os mesmos participantes. Sem isso, nada é atribuído.
- Havendo mais de uma configuração para as mesmas pessoas, escolha qual usar na tela inicial.
- Excluir um atendente exclui as equipes em que ele participa.
- Empresas marcadas como "somente fins de semana e feriados" (LUCKY) abrem aos sábados e domingos,
  ou quando **Hoje é feriado** estiver marcado. O app não tem calendário de feriados.

## Modos de abertura

Na tela **Equipe de hoje**, depois de selecionar os atendentes:

- **Equipe completa:** oferece as empresas de todos, com tudo marcado.
- **Somente minhas empresas:** oferece só as do **operador**, conforme a divisão da equipe de hoje. Empresas de outros
  atendentes (por exemplo, a PEDRO do Eduardo) não são abertas. O operador nunca é presumido: escolha-o ao lado dos
  modos ou em Configurações. Se ele não estiver na equipe de hoje, o app avisa e não inicia.
- **Personalizado:** mostra todos os cards. Parte do que estava marcado e você marca ou desmarca à vontade.

Cada empresa tem uma caixa de seleção. Marcar ou desmarcar vale só para aquela abertura e **não altera a equipe**.
Ao clicar em iniciar, aparece um resumo (atendentes, empresas, links, não selecionadas) para confirmar.
A aba **Ordem das abas** mostra o andamento, e o **Histórico** registra o modo usado.

## Tema

Claro, escuro ou automático (segue o sistema), em Configurações ou no botão do menu lateral. A escolha fica salva.

## Atualizando da versão anterior

A cada atualização do banco, uma cópia (`central.db.v1.bak`, `central.db.v2.bak`...) é criada ao lado dele.

Substitua a pasta do programa; o banco fica em outra pasta e é atualizado sozinho. Antes disso é criada
a cópia `central.db.v1.bak`. A distribuição antiga vira a equipe "Distribuição anterior", que você pode
editar ou excluir. Se você usou os dados de exemplo (Empresa A, B...), exclua-os. Backups JSON antigos
continuam podendo ser importados.

## Logins diferentes no mesmo sistema

Se duas empresas usam o mesmo endereço com contas diferentes, crie um perfil do Chrome para cada uma.
Abra `chrome://version` dentro do perfil, veja o final de "Caminho do perfil" (ex.: `Profile 1`)
e informe esse valor no campo **Perfil do Chrome** da empresa.

## Comportamento e limites

- Duplicados: o mesmo endereço, no mesmo perfil, abre uma vez por início (pode ser desativado em Configurações).
- O app não enxerga abas já abertas: iniciar de novo abre outras. Ele nunca fecha abas.
- "Abas enviadas" significa que o navegador recebeu o pedido, não que a página carregou.
- Não há campo de senha. A detecção de senhas em observações e links é só uma proteção contra descuido.

## Levar o cadastro para outro computador

**Configurações** > Exportar cadastros, e Importar no outro. O arquivo não tem senhas, mas tem
logins, links e observações: trate-o como material interno. Importar substitui o cadastro atual.

## Estrutura

    main.py               inicialização
    app/database.py       esquema SQLite e migrações
    app/models.py         atendente, empresa, link, equipe
    app/repository.py     acesso ao banco
    app/validators.py     validações
    app/planner.py        o que abrir, em que ordem, sem duplicar
    app/browser.py        localizar e chamar o navegador
    app/backup.py         exportar e importar
    app/seed.py           equipes iniciais
    app/paths.py          pasta dos dados
    app/ui/               telas, tema (theme.py) e ícones (icons.py)
    tests/                testes automatizados

Para expandir (escalas, turnos, modelos por dia): acrescente uma migração em `database.py`,
os métodos no `repository.py` e faça o modelo apenas pré-selecionar os atendentes e a configuração na tela inicial.

## Testes

    pip install -r requirements-dev.txt
    python -m pytest
