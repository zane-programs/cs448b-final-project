// File types the bundler can import besides code. (Images are declared by Next.js itself.)

declare module "*.csv" {
  /** One object per row, keyed by the header line. Every value is a string. */
  const rows: Record<string, string>[];
  export default rows;
}
