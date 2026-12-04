import type { ReactNode } from 'react'

export interface DataTableColumn<T extends object> {
  key: (keyof T & string) | (string & {})
  header: string
  render?: (row: T) => ReactNode
  mono?: boolean
}

interface DataTableProps<T extends object> {
  columns: DataTableColumn<T>[]
  rows: T[]
  rowKey: keyof T
  emptyMessage: string
}

export function DataTable<T extends object>({
  columns,
  rows,
  rowKey,
  emptyMessage,
}: DataTableProps<T>) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200">
      <table className="w-full min-w-[620px] border-collapse text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            {columns.map((column) => <th key={String(column.key)} className="px-4 py-3 font-semibold">{column.header}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          {rows.length ? rows.map((row) => (
            <tr key={String(row[rowKey])} className="hover:bg-slate-50/70">
              {columns.map((column) => (
                <td key={String(column.key)} className={`px-4 py-4 text-slate-700 ${column.mono ? 'mono text-xs' : ''}`}>
                  {column.render
                    ? column.render(row)
                    : String((row as Record<string, unknown>)[String(column.key)] ?? '—')}
                </td>
              ))}
            </tr>
          )) : (
            <tr><td colSpan={columns.length} className="px-4 py-10 text-center text-slate-500">{emptyMessage}</td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
