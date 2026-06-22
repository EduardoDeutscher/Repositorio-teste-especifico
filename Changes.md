# 📋 Alterações Realizadas

Este documento descreve os problemas encontrados na base de código original, as melhorias aplicadas e as decisões tomadas ao longo do processo.

---

## 🐛 Bugs Corrigidos

### 1. `DELETE` apagava o usuário errado
A query de exclusão usava `user_id + 1` em vez de `user_id`, fazendo com que a requisição de deletar o usuário N apagasse o usuário N+1.

### 2. `PATCH` ignorava `is_active: false`
A condição `if payload.is_active:` é falsa quando o valor enviado é `False`, o que fazia com que desativar um usuário não funcionasse. Corrigido para `if payload.is_active is not None:`, que verifica se o campo foi enviado, não se é verdadeiro.

### 3. Verificação de email duplicado comparava campos errados
A query de duplicidade comparava `User.name == payload.email` (nome do banco com o email recebido), o que nunca fazia sentido. Corrigido para comparar `User.email == email`.

### 4. Endpoint legado sem nenhuma validação
O endpoint `POST /users/create` não validava nome, email nem senha antes de criar o usuário. As mesmas validações da rota principal foram aplicadas.

---

## 🔒 Segurança

### 5. Senha salva e retornada em texto puro
A senha era salva sem hash no banco e devolvida em todas as respostas da API. Foram feitas duas correções:
- **Hash com bcrypt** aplicado antes de salvar (`hashear_senha()`), tanto na criação quanto na atualização.
- **Campo `password` removido** do `user_to_dict`, garantindo que a senha nunca apareça nas respostas.
- O `database/seed.py` também foi atualizado para salvar as senhas dos usuários de teste com hash, mantendo consistência com os usuários criados pela API.

### 6. Validação de email insuficiente
A verificação original era apenas `"@" not in payload.email`, o que aceitava qualquer string com um `@`. Substituído por uma expressão regular (`^[^@\s]+@[^@\s]+\.[^@\s]+$`) que valida o formato de forma mais robusta.

### 7. Endpoint de debug exposto
O endpoint `GET /debug/users-count`, sem nenhuma proteção, foi removido do `main.py`.

### 8. Banco de dados versionado no Git
O arquivo `dev.db` não deve estar no controle de versão. `*.db` foi adicionado ao `.gitignore`.

---

## 🏗️ Organização e Qualidade

### 9. Validações centralizadas em funções auxiliares
As regras de validação de nome, email e senha foram extraídas para funções reutilizáveis (`validar_nome`, `validar_email`, `validar_senha`) no topo do `router.py`. Com isso, `create_user`, `create_user_legacy` e `update_user` aplicam exatamente as mesmas regras sem duplicar código.

**Regras de validação definidas:**
- Nome: mínimo 3, máximo 120 caracteres (sem espaços nas pontas)
- Email: formato validado via regex
- Senha: mínimo 8 caracteres, pelo menos 1 letra maiúscula, 1 minúscula e 1 número

### 10. Normalização de email
Email é sempre salvo em letras minúsculas e sem espaços nas pontas (`.strip().lower()`), tanto na criação quanto na atualização. A verificação de duplicidade também compara com o valor já normalizado, evitando que `Joao@Teste.com` e `joao@teste.com` sejam considerados emails diferentes.

### 11. Paginação corrigida em `GET /users/`
O campo `total` retornava `len(users)` (tamanho da página atual), não o total real de registros no banco. Corrigido com uma query separada usando `SELECT COUNT(*)`. Também foram adicionados limites para os parâmetros `skip` (mínimo 0) e `limit` (entre 1 e 100).

### 12. Status HTTP correto em `GET /users/{user_id}`
Quando o usuário não era encontrado, a API retornava `200 OK` com `{"ok": false}` no corpo. Corrigido para retornar `404 Not Found`, que é o padrão HTTP correto para "recurso não encontrado".

### 13. `updated_at` não era atualizado
O campo `updated_at` nunca era preenchido pelo `update_user`, porque a entidade não tem `onupdate` automático. Adicionado `user.updated_at = utc_now()` antes do commit.

### 14. Padronização de formato de resposta e erros
- Todas as respostas de sucesso seguem o formato `{"message": "...", "data": {...}}`.
- Todos os erros usam `HTTPException` do FastAPI (formato padrão `{"detail": "..."}`), substituindo a função `erro()` customizada que gerava um formato diferente e com mensagens informais.

### 15. Limpeza de código morto
Removidos do `main.py`: funções `resposta_erro`, `email_parece_valido` e `buscar_usuario_na_main`, que não eram chamadas em lugar nenhum.

Removido `repository/users.py`: a camada de repositório existia mas era completamente ignorada pelo `router.py`, que reimplementava toda a lógica de banco diretamente. Manter os dois gerava confusão sobre qual era a "fonte da verdade", e o repositório ainda tinha todos os bugs originais. A decisão foi remover o arquivo em vez de refatorar o router para usá-lo, já que isso representaria uma reescrita maior sem ganho proporcional para o tamanho atual do projeto.
