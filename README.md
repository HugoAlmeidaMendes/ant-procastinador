# ANT-PROCASTINADOR

Assistente desktop de rotina e disciplina pessoal, desenvolvido em Python. Organize sua semana, receba lembretes e registre o que aprendeu.

## Recursos
- Rotina semanal personalizável e configuração inicial.
- Lembretes prioritários recorrentes e adiamento de 15 minutos.
- Diário de aprendizado, histórico e calendário de consistência.
- Inicialização automática opcional no Windows e execução em segundo plano.
- Dados locais, sem cadastro ou conexão externa.

## Instalação (Windows)
Requer Python 3.10+ com Tkinter.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Na primeira execução, salve seu nome e preferências, depois adicione atividades e selecione os dias da semana. Marque atividades de estudo para registrar uma reflexão ao concluí-las. Atividades prioritárias repetem os alertas após fechar o aviso, até o horário limite. Fechar a janela mantém o programa ativo; use Configurações para encerrar ou desativar a inicialização automática. O sistema operacional também pode encerrar o processo.

## Gerar executável
```powershell
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\python -m PyInstaller --onefile --windowed --name ant-procastinador main.py
```
O executável será criado em `dist/`. Mantenha-o em um local fixo antes de habilitar a inicialização automática.

## Privacidade
Os dados ficam em `%LOCALAPPDATA%/AntProcastinador/data.json` no Windows. Não são enviados para servidores. Faça backup desse arquivo para preservar o histórico. A sequência conta dias com pelo menos uma atividade concluída, não horas de estudo.

## Estado do projeto
Versão inicial. Interface Tkinter; integração de inicialização automática destinada ao Windows. Testes em Windows ainda necessários. Não inclui binário pré-compilado.
