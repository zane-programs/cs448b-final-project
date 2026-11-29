import { csvParse } from 'd3-dsv'

/**
 * Bundle `import rows from './table.csv'` as an array of row objects.
 * Every value is a string, exactly as written in the file; convert columns where you use them.
 */
export default function csvLoader(source) {
  return `export default ${JSON.stringify(csvParse(source))};`
}
