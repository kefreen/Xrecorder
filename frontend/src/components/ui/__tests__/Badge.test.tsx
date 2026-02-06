import { render, screen } from '@testing-library/react'
import { Badge } from '../Badge'

describe('Badge', () => {
  it('renders with status text', () => {
    render(<Badge status="completed" />)
    expect(screen.getByText('completed')).toBeInTheDocument()
  })

  it('renders children over status', () => {
    render(<Badge status="completed">Custom Text</Badge>)
    expect(screen.getByText('Custom Text')).toBeInTheDocument()
  })

  it('maps status to correct variant', () => {
    const { container } = render(<Badge status="completed" />)
    expect(container.firstChild).toHaveClass('bg-green-100')
  })

  it('maps pending status to warning', () => {
    const { container } = render(<Badge status="pending" />)
    expect(container.firstChild).toHaveClass('bg-yellow-100')
  })

  it('maps failed status to danger', () => {
    const { container } = render(<Badge status="failed" />)
    expect(container.firstChild).toHaveClass('bg-red-100')
  })

  it('maps processing status to info', () => {
    const { container } = render(<Badge status="processing" />)
    expect(container.firstChild).toHaveClass('bg-blue-100')
  })

  it('uses explicit variant over status', () => {
    const { container } = render(<Badge status="completed" variant="danger" />)
    expect(container.firstChild).toHaveClass('bg-red-100')
  })

  it('defaults to default variant for unknown status', () => {
    const { container } = render(<Badge status="unknown" />)
    expect(container.firstChild).toHaveClass('bg-slate-100')
  })

  it('replaces underscores with spaces in status', () => {
    render(<Badge status="in_progress" />)
    expect(screen.getByText('in progress')).toBeInTheDocument()
  })

  it('applies custom className', () => {
    const { container } = render(<Badge status="active" className="custom" />)
    expect(container.firstChild).toHaveClass('custom')
  })
})
