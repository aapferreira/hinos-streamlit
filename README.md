https://hinos-igreja.streamlit.app/

deactivate
rm -rf venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py

Os usuários da aplicação estão solicitando que as listas criadas e efetivamente geradas sejam colocadas em um grid que ficará abaixo do botão "Limpar" quando não houverem cânticos gerados e abaixo dos cânticos gerados quando houver.

O grid deverá conter duas colunas:
- Data/Hora (contendo a data e hora que a lista foi gerada)
- Cânticos escolhidos (contendo os cânticos que foram escolhidos para aquela geração)

Tais listas poderão ser clicadas para carregar novamente os cânticos contidos naquela lista.

O grid deverá ser ordenado em ordem decrescente através da coluna Data/Hora.

Todos os usuário utilizando a aplicação poderão ver todas as listas disponíveis

Tais dados deverão serão salvos em um banco supabase online.