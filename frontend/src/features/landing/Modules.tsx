import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Icon } from '../../components/Icon'
import type { IconName } from '../../components/Icon'
import { PAGE } from './layout'

const GROUPS: { title: string; modules: [IconName, string, string][] }[] = [
  {
    title: 'Selling',
    modules: [
      ['cases', 'Invoice cases', 'What disagrees, and the question to the buyer.'],
      ['orders', 'Orders', 'What is late or short, and who is responsible.'],
      ['payments', 'Payments', 'Bank receipts matched to invoices, and what is still owed.'],
    ],
  },
  {
    title: 'Making',
    modules: [
      ['stock', 'Material', 'What orders need against stock and supplier deliveries.'],
      ['capacity', 'Machine hours', 'Which promised dates the working hours cannot meet.'],
      [
        'procurement',
        'Procurement',
        'Quotations side by side, then the order and the delivery checked.',
      ],
    ],
  },
  {
    title: 'Company',
    modules: [
      [
        'records',
        'Records',
        'Licences and certificates before they end, and a pack for your accountant.',
      ],
      [
        'knowledge',
        'Knowledge',
        'Your approved policies and past resolutions, quoted with the page.',
      ],
      ['audit', 'Audit', 'Who confirmed, approved or sent each thing.'],
    ],
  },
]

/** Everything in the product, grouped as its navigation is. */
export function Modules() {
  return (
    <Box
      component="section"
      id="everything"
      aria-labelledby="everything-heading"
      sx={{ bgcolor: 'background.default', py: { xs: 20, md: 28 } }}
    >
      <Box sx={PAGE}>
        <Typography
          id="everything-heading"
          variant="h4"
          component="h2"
          sx={{ fontSize: { xs: '1.75rem', md: '2.5rem' }, lineHeight: 1.12, maxWidth: '22ch' }}
        >
          One workspace for the work around an order
        </Typography>
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'repeat(3, minmax(0, 1fr))' },
            columnGap: 16,
            rowGap: 14,
            mt: 14,
          }}
        >
          {GROUPS.map(({ title, modules }) => (
            <div key={title}>
              <Typography variant="h6" component="h3" sx={{ mb: 5 }}>
                {title}
              </Typography>
              <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0, display: 'grid', gap: 6 }}>
                {modules.map(([icon, name, text]) => (
                  <Box component="li" key={name} sx={{ display: 'flex', gap: 3 }}>
                    <Icon name={icon} sx={{ color: 'primary.main', fontSize: 22 }} />
                    <Typography>
                      <strong>{name}.</strong>{' '}
                      <Box component="span" sx={{ color: 'text.secondary' }}>
                        {text}
                      </Box>
                    </Typography>
                  </Box>
                ))}
              </Box>
            </div>
          ))}
        </Box>
      </Box>
    </Box>
  )
}
