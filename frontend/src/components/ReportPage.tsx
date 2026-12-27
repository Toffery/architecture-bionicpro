import React, { useState } from 'react';
import { useKeycloak } from '@react-keycloak/web';
import { cells, columns, downloadCsv, fetchReport, formatDate, Report } from './report';

const primary = 'rounded bg-blue-700 px-4 py-2 text-white hover:bg-blue-800 disabled:opacity-60';
const dateInput = 'ml-2 rounded border border-gray-300 p-2';
const cell = 'px-4 py-3 text-right first:text-left [&:nth-child(2)]:text-left';

function ReportForm() {
  const { keycloak } = useKeycloak();
  const [custom, setCustom] = useState(false);
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  function resetResult() {
    setReport(null);
    setError('');
  }

  async function getReport(event: React.FormEvent) {
    event.preventDefault();
    resetResult();
    if (custom && from > to) {
      setError('Дата начала позже даты окончания.');
      return;
    }
    setLoading(true);
    try {
      await keycloak.updateToken(30);
      if (!keycloak.token) throw new Error('Сессия истекла. Войдите заново.');
      const period = custom ? '?' + new URLSearchParams({ from, to }) : '';
      setReport(await fetchReport(keycloak.token, period));
    } catch (err) {
      setError(err instanceof TypeError ? 'Сервис отчётов недоступен. Попробуйте позже.' :
        err instanceof Error ? err.message : 'Не удалось обновить сессию. Войдите заново.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <form onSubmit={getReport} onChange={resetResult}>
        <fieldset disabled={loading} className="space-y-4">
          <div className="flex items-center gap-5">
            <label><input type="radio" name="period" checked={!custom}
              onChange={() => setCustom(false)} /> Вся история</label>
            <label><input type="radio" name="period" checked={custom}
              onChange={() => setCustom(true)} /> Выбрать период</label>
            <button type="submit" className={primary + ' ml-auto'}>
              {loading ? 'Загрузка…' : 'Получить отчёт'}
            </button>
          </div>
          {custom && (
            <div className="flex gap-5">
              <label>С<input type="date" required className={dateInput} value={from}
                onChange={event => setFrom(event.target.value)} /></label>
              <label>По<input type="date" required className={dateInput} value={to}
                onChange={event => setTo(event.target.value)} /></label>
            </div>
          )}
        </fieldset>
        {error && <p role="alert" className="mt-4 text-red-700">{error}</p>}
      </form>

      {report && (
        <section className="mt-6 space-y-4 border-t pt-5">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">{formatDate(report.period_from)} — {formatDate(report.period_to)}</h2>
            <button className="text-blue-700 hover:underline" onClick={() => downloadCsv(report)}>Скачать CSV</button>
          </div>
          {report.missing_dates.length > 0 && (
            <p role="status" className="max-h-32 overflow-auto rounded bg-amber-50 p-3 text-amber-900">
              Отчёт сформирован частично. Данные за {report.missing_dates.map(formatDate).join(', ')} недоступны.
            </p>
          )}
          {report.rows.length === 0 ? (
            <p>За обработанные дни движений не зарегистрировано.</p>
          ) : (
            <table className="w-full text-sm tabular-nums">
              <thead className="bg-gray-100">
                <tr>{columns.map(title => <th className={cell} key={title} scope="col">{title}</th>)}</tr>
              </thead>
              <tbody>
                {report.rows.map(row => (
                  <tr className="border-t" key={row.report_date + row.prosthesis_id}>
                    {cells(row).map((value, i) => <td className={cell} key={columns[i]}>{value}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      )}
    </>
  );
}

export default function ReportPage() {
  const { keycloak, initialized } = useKeycloak();
  if (!initialized) return <p>Загрузка…</p>;

  return (
    <div className="min-h-screen bg-gray-100 py-16 text-gray-900">
      <main className="mx-auto max-w-3xl rounded-lg bg-white p-8 shadow">
        <div className="mb-6 flex items-center justify-between">
          <h1 className="text-2xl font-bold">Отчёт о работе протеза</h1>
          {keycloak.authenticated && (
            <div className="flex items-center gap-4">
              <span className="text-gray-600">{keycloak.tokenParsed?.preferred_username}</span>
              <button onClick={() => keycloak.logout()} className="text-blue-700 hover:underline">Выйти</button>
            </div>
          )}
        </div>
        {keycloak.authenticated
          ? <ReportForm key={keycloak.subject} />
          : <button onClick={() => keycloak.login()} className={primary}>Войти</button>}
      </main>
    </div>
  );
}
