import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { Navigation } from './Navigation'
import { PageTabs } from './PageTabs'
import { SidePanel } from './SidePanel'

function Address() {
  return <output data-testid="address">{useLocation().search}</output>
}

function tabs(address = '/') {
  render(
    <MemoryRouter initialEntries={[address]}>
      <PageTabs
        label="Parts"
        tabs={[
          { id: 'one', label: 'One', done: true, content: <input aria-label="Note" /> },
          { id: 'two', label: 'Two', content: <p>Second</p> },
        ]}
      />
      <Address />
    </MemoryRouter>,
  )
}

describe('page tabs', () => {
  it('show one part, remember it in the address and keep what was typed in the others', () => {
    tabs()
    fireEvent.change(screen.getByLabelText('Note'), { target: { value: 'half done' } })
    expect(screen.getByText('Second')).not.toBeVisible()
    fireEvent.click(screen.getByRole('tab', { name: 'Two' }))
    expect(screen.getByText('Second')).toBeVisible()
    expect(screen.getByTestId('address')).toHaveTextContent('?part=two')
    fireEvent.click(screen.getByTestId('tab-one'))
    expect(screen.getByLabelText('Note')).toHaveValue('half done')
  })

  it('open the part the address names, or the first when it names none of them', () => {
    tabs('/?part=two')
    expect(screen.getByText('Second')).toBeVisible()
    tabs('/?part=gone')
    expect(screen.getAllByLabelText('Note')[1]).toBeVisible()
  })

  it('say which parts are finished in words too', () => {
    tabs()
    expect(screen.getByRole('tab', { name: 'Done One' })).toHaveAttribute('aria-selected', 'true')
  })
})

describe('side panel', () => {
  it('is a named dialog that Escape and its button close', () => {
    const onClose = vi.fn()
    render(
      <SidePanel open title="New order" onClose={onClose}>
        <p>Form</p>
      </SidePanel>,
    )
    const panel = screen.getByRole('dialog', { name: 'New order' })
    fireEvent.click(screen.getByRole('button', { name: 'Close' }))
    fireEvent.keyDown(panel, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('takes its content away once closed', async () => {
    const { rerender } = render(
      <SidePanel open title="New order" onClose={vi.fn()}>
        <p>Form</p>
      </SidePanel>,
    )
    rerender(
      <SidePanel open={false} title="New order" onClose={vi.fn()}>
        <p>Form</p>
      </SidePanel>,
    )
    await waitFor(() => expect(screen.queryByText('Form')).toBeNull())
  })
})

describe('navigation', () => {
  it('groups the pages a person may open, and never drops one it does not know', () => {
    render(
      <MemoryRouter initialEntries={['/orders']}>
        <Navigation
          pages={[
            { path: '/orders', label: 'Orders' },
            { path: '/cases', label: 'Cases' },
            { path: '/new', label: 'Something new' },
          ]}
        />
      </MemoryRouter>,
    )
    expect(screen.getAllByRole('link').map((l) => l.textContent)).toEqual([
      'Cases',
      'Orders',
      'Something new',
    ])
    expect(screen.getByText('Selling')).toBeInTheDocument()
    expect(screen.queryByText('Making')).toBeNull()
    expect(screen.getByRole('link', { name: 'Orders' })).toHaveAttribute('aria-current', 'page')
  })
})
