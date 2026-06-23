import { ScrollArea, Table } from '@mantine/core'
import { formatCell } from './format'

interface MatrixTableProps {
  timestamps: string[]
  tickers: string[]
  data: (number | null)[][]
}

export function MatrixTable({ timestamps, tickers, data }: MatrixTableProps) {
  return (
    <ScrollArea.Autosize mah={340} type="auto">
      <Table striped withTableBorder withColumnBorders stickyHeader fz="xs" verticalSpacing={2}>
        <Table.Thead>
          <Table.Tr>
            <Table.Th />
            {tickers.map((ticker) => (
              <Table.Th key={ticker}>{ticker}</Table.Th>
            ))}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {timestamps.map((ts, row) => (
            <Table.Tr key={ts}>
              <Table.Td c="dimmed">{ts}</Table.Td>
              {tickers.map((ticker, col) => (
                <Table.Td key={ticker} ta="right">
                  {formatCell(data[row]?.[col] ?? null)}
                </Table.Td>
              ))}
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </ScrollArea.Autosize>
  )
}
