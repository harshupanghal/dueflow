import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import { useSession } from '../../api/session'
import { roleName } from '../../components/roles'
import { NameForm } from './NameForm'
import { PasswordByMail } from './PasswordByMail'
import { PasswordForm } from './PasswordForm'
import { SettingsSection } from './SettingsSection'

/** The person: the same in every workspace of their address. */
export function ProfilePanel() {
  const { me } = useSession()
  if (!me) return null
  const { signInMethods = ['password'], workspaces = [] } = me
  const hasPassword = signInMethods.includes('password')
  return (
    <>
      <SettingsSection title="You" hint="The same in every workspace you belong to.">
        <Typography sx={{ mb: 4, overflowWrap: 'anywhere' }}>
          {me.email}
          <Typography
            component="span"
            variant="body2"
            color="textSecondary"
            sx={{ display: 'block' }}
          >
            You sign in with{' '}
            {signInMethods.map((m) => (m === 'google' ? 'Google' : 'a password')).join(' or ')}.
          </Typography>
        </Typography>
        <NameForm
          label="Your name"
          testId="profile-name"
          path="/v1/me"
          current={me.name ?? ''}
          autoComplete="name"
          optional
        />
      </SettingsSection>
      <SettingsSection
        title="Password"
        hint={
          hasPassword
            ? 'Changing it signs you out everywhere except here.'
            : 'You have none yet. Set one to sign in without Google too.'
        }
      >
        {hasPassword ? <PasswordForm /> : <PasswordByMail email={me.email} />}
      </SettingsSection>
      <SettingsSection title="Your workspaces" hint="Your role can differ in each.">
        <List disablePadding>
          {workspaces.map((w) => (
            <ListItem key={w.workspaceId} divider sx={{ px: 0 }}>
              <ListItemText
                primary={w.name}
                secondary={w.erasedAt ? `${roleName(w.role)} · deleted` : roleName(w.role)}
              />
            </ListItem>
          ))}
        </List>
      </SettingsSection>
    </>
  )
}
