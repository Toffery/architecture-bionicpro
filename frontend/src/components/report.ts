export interface Report {
  period_from: string;
  period_to: string;
  missing_dates: string[];
  rows: {
    report_date: string;
    prosthesis_id: string;
    movement_count: number;
    avg_response_ms: number;
  }[];
}

export function formatDate(day: string) {
  return day.split('-').reverse().join('.');
}

export const columns = ['Дата', 'Протез', 'Движения', 'Средний отклик, мс'];

export function cells(row: Report['rows'][number]) {
  return [
    formatDate(row.report_date),
    row.prosthesis_id,
    String(row.movement_count),
    String(row.avg_response_ms).replace('.', ','),
  ];
}

function csvCell(value: string) {
  const text = /^\s*[=+@-]/.test(value) ? "'" + value : value;
  return /[;"\r\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
}

export function downloadCsv(report: Report) {
  const csv = [columns, ...report.rows.map(cells)]
    .map(row => row.map(csvCell).join(';'))
    .join('\r\n');
  const file = new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  const suffix = report.missing_dates.length ? '_partial' : '';
  link.download = `report_${report.period_from}_${report.period_to}${suffix}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export async function fetchReport(token: string, period: string): Promise<Report> {
  const response = await fetch(`${process.env.REACT_APP_API_URL}/reports${period}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (response.status === 401) throw new Error('Сессия истекла. Войдите заново.');
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    throw new Error(typeof detail === 'string' ? detail : 'Не удалось получить отчёт.');
  }
  return response.json();
}
