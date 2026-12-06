ДЗ6. Статический анализ и CI

https://github.com/DanyKaystery/task6-static-analysis

Нужны Python 3.12 и Java 17 в PATH.

установка зависимостей
python -m pip install -r requirements-analysis.txt

полная последовательная проверка
python scripts/run_checks.py

Локально прошли 6 анализаторов, 114 тестов и дополнительные проверки tests.

Аналитическая часть находится в ANALYSIS.txt. Автоматический фактический отчёт находится в reports/factual.md, полные журналы рядом. Исходный вывод до исправлений находится в evidence/before, разница кода в evidence/changes.patch.

Workflow находится в .github/workflows/static-analysis.yml и запускается на push и pull_request. После успешной проверки полный отчёт доступен в job summary и artifact static-analysis-report на странице запуска Actions.
