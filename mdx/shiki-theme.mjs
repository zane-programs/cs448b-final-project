// The code-block colours, as a Shiki (TextMate) theme.
//
// It carries over the cues from Zane's blog theme, moved to a light page: keywords in the accent
// red at medium weight, numbers amber, strings purple, comments grey italic, headings bold, and
// in Markdown samples **bold** shown bold and `inline code` in blue (rehype-code.mjs also gives
// that last one a tinted background). Every colour has at least 4.5:1 contrast on the code-block
// background, which WCAG AA asks of text this size.

const ink = '#1c1b1a'
const grey = '#66625c'
const accent = '#8c1515'
const amber = '#7a4a00'
const purple = '#6b3fa0'
const blue = '#0b5a94'
const green = '#1e6540'

export const background = '#f6f5f2'

export default {
  name: 'article-light',
  type: 'light',
  colors: {
    'editor.background': background,
    'editor.foreground': ink,
  },
  tokenColors: [
    {
      scope: ['comment', 'punctuation.definition.comment', 'markup.quote'],
      settings: { foreground: grey, fontStyle: 'italic' },
    },
    {
      scope: ['keyword', 'storage', 'storage.type', 'keyword.operator.new', 'keyword.operator.expression'],
      settings: { foreground: accent },
    },
    { scope: ['keyword.operator', 'punctuation', 'meta.brace'], settings: { foreground: ink } },
    {
      scope: [
        'constant.numeric',
        'constant.language',
        'constant.character',
        'variable.other.constant',
        'support.constant',
      ],
      settings: { foreground: amber },
    },
    { scope: ['string', 'string.template', 'punctuation.definition.string'], settings: { foreground: purple } },
    { scope: ['string.regexp', 'markup.underline.link', 'string.other.link'], settings: { foreground: purple } },
    {
      scope: ['entity.name.function', 'support.function', 'meta.function-call entity.name.function'],
      settings: { foreground: blue },
    },
    {
      scope: ['entity.name.type', 'entity.name.class', 'support.type', 'support.class', 'entity.other.inherited-class'],
      settings: { foreground: amber },
    },
    {
      scope: ['entity.name.tag', 'support.class.component', 'punctuation.definition.tag'],
      settings: { foreground: accent },
    },
    { scope: ['entity.other.attribute-name'], settings: { foreground: amber } },
    {
      scope: ['support.type.property-name', 'meta.object-literal.key', 'entity.name.tag.yaml'],
      settings: { foreground: ink },
    },
    { scope: ['variable.language', 'variable.parameter'], settings: { foreground: ink } },
    {
      scope: ['meta.directive', 'meta.preprocessor', 'entity.name.section.group-title'],
      settings: { foreground: grey },
    },
    {
      scope: ['markup.heading', 'entity.name.section', 'punctuation.definition.heading'],
      settings: { foreground: ink, fontStyle: 'bold' },
    },
    { scope: ['markup.bold', 'punctuation.definition.bold'], settings: { fontStyle: 'bold' } },
    { scope: ['markup.italic', 'punctuation.definition.italic'], settings: { fontStyle: 'italic' } },
    {
      scope: ['markup.inline.raw', 'markup.raw', 'markup.fenced_code.block', 'punctuation.definition.raw'],
      settings: { foreground: blue },
    },
    {
      scope: ['markup.list punctuation.definition.list', 'punctuation.definition.list.begin'],
      settings: { foreground: amber },
    },
    { scope: ['markup.inserted'], settings: { foreground: green } },
    { scope: ['markup.deleted'], settings: { foreground: accent } },
  ],
}
