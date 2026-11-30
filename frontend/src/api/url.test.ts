import { describe, expect, it } from 'vitest'

import { safeHttpUrl } from './url'

describe('safeHttpUrl', () => {
  it('aceita URLs http e https absolutas', () => {
    expect(safeHttpUrl('https://www.planalto.gov.br/ccivil_03/')).toBe(
      'https://www.planalto.gov.br/ccivil_03/',
    )
    expect(safeHttpUrl('  http://example.com/legislacao  ')).toBe('http://example.com/legislacao')
  })

  it.each([
    'javascript:alert(document.cookie)',
    'JavaScript:alert(1)',
    'data:text/html,<script>alert(1)</script>',
    'file:///etc/passwd',
    'vbscript:msgbox(1)',
  ])('rejeita esquema perigoso: %s', (value) => {
    expect(safeHttpUrl(value)).toBeNull()
  })

  it.each([
    '//evil.example.com',
    '/caminho/relativo',
    'www.example.com',
    'https://exa mple.com',
    'https://example.com\\@evil.com',
    '',
    '   ',
  ])('rejeita URL inválida: %s', (value) => {
    expect(safeHttpUrl(value)).toBeNull()
  })

  it('rejeita valores nulos e URLs acima de 500 caracteres', () => {
    expect(safeHttpUrl(null)).toBeNull()
    expect(safeHttpUrl(undefined)).toBeNull()
    expect(safeHttpUrl(`https://example.com/${'a'.repeat(500)}`)).toBeNull()
  })
})
