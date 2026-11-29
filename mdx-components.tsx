// Everything listed here can be used in an article without importing it.
// Next.js finds this file by its name; the editor reads the `MDXProvidedComponents` type below
// to complete these names and check their props inside .mdx files.

import type { MDXComponents } from "mdx/types";
import CellSource from "@/components/CellSource";
import CodeBlock from "@/components/CodeBlock";
import Figure from "@/components/Figure";
import Masthead from "@/components/Masthead";
import { Aside, Note, PullQuote, TaskCheckbox } from "@/components/prose";
import Table from "@/components/Table";
import { Reset, Select, Slider, Toggle, Value } from "@/notebook/controls";
import D3 from "@/notebook/D3";
import { Scrolly, Step, Sticky } from "@/notebook/Scrolly";

const components = {
  // Notebook
  D3,
  CellSource,
  Value,
  Slider,
  Select,
  Toggle,
  Reset,
  Scrolly,
  Sticky,
  Step,
  // Prose
  Masthead,
  Figure,
  Aside,
  PullQuote,
  Note,
  // Markdown elements drawn by our own components
  pre: CodeBlock,
  table: Table,
  input: TaskCheckbox,
} satisfies MDXComponents;

declare global {
  type MDXProvidedComponents = typeof components;
}

export function useMDXComponents(): MDXComponents {
  return components;
}
