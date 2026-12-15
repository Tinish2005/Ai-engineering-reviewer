import Editor from '@monaco-editor/react';

const THEME = 'reviewer-graphite';
const MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';

function defineTheme(monaco) {
  monaco.editor.defineTheme(THEME, {
    base: 'vs-dark',
    inherit: true,
    rules: [],
    colors: {
      'editor.background': '#181B1F',
      'editorGutter.background': '#161A1E',
      'editorLineNumber.foreground': '#5B636D',
      'editorLineNumber.activeForeground': '#AEB3BA',
      'editor.lineHighlightBackground': '#1F2328',
      'editor.selectionBackground': '#397D7866',
      'editorCursor.foreground': '#E8EAED',
    },
  });
}

export default function MonacoEditor({ value, onChange, language = 'python' }) {
  return (
    <div className="ed">
      <Editor
        height="100%"
        language={language}
        theme={THEME}
        beforeMount={defineTheme}
        value={value}
        onChange={v => onChange(v ?? '')}
        options={{ minimap: { enabled: false }, automaticLayout: true, fontSize: 13, lineHeight: 21, fontFamily: MONO, scrollBeyondLastLine: false, padding: { top: 12, bottom: 12 }, ariaLabel: 'Source code editor' }}
      />
      {!value && <div className="ed-ph" aria-hidden="true">Paste Python, Java, C or C++ code here</div>}
    </div>
  );
}
