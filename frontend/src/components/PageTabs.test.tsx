import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import { render } from '@testing-library/react'
import { expect, test } from 'vitest'
import { AppThemeProvider } from '../theme/AppThemeProvider'

/** What the style sheets say for the element; jsdom's computed style leaves nested rules out. */
function displaysOf(element: Element): string[] {
  return [...document.styleSheets]
    .flatMap((sheet) => [...sheet.cssRules])
    .filter((rule): rule is CSSStyleRule => 'selectorText' in rule && !rule.cssText.includes('::'))
    .filter((rule) => element.matches(rule.selectorText))
    .map((rule) => rule.style.display)
    .filter(Boolean)
}

test('an arrow that cannot be used keeps its place, so the row does not jump back', () => {
  const { container } = render(
    <AppThemeProvider>
      <Tabs value="a" variant="scrollable" scrollButtons allowScrollButtonsMobile>
        <Tab value="a" label="First" />
        <Tab value="b" label="Second" />
      </Tabs>
    </AppThemeProvider>,
  )
  const arrows = [...container.querySelectorAll('.MuiTabs-scrollButtons.Mui-disabled')]
  expect(arrows).not.toHaveLength(0)
  for (const arrow of arrows) {
    expect(displaysOf(arrow)).toContain('inline-flex')
    expect(displaysOf(arrow)).not.toContain('none')
  }
})
