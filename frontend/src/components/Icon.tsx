import SvgIcon from '@mui/material/SvgIcon'
import type { SvgIconProps } from '@mui/material/SvgIcon'
import type { IconWeight } from '@phosphor-icons/react'
// One file per icon: only the icons named here reach the browser.
import { ArrowLeft } from '@phosphor-icons/react/dist/csr/ArrowLeft'
import { ArrowRight } from '@phosphor-icons/react/dist/csr/ArrowRight'
import { Bank } from '@phosphor-icons/react/dist/csr/Bank'
import { BookOpenText } from '@phosphor-icons/react/dist/csr/BookOpenText'
import { CaretDown } from '@phosphor-icons/react/dist/csr/CaretDown'
import { CaretLeft } from '@phosphor-icons/react/dist/csr/CaretLeft'
import { CaretRight } from '@phosphor-icons/react/dist/csr/CaretRight'
import { CaretUp } from '@phosphor-icons/react/dist/csr/CaretUp'
import { CaretUpDown } from '@phosphor-icons/react/dist/csr/CaretUpDown'
import { Certificate } from '@phosphor-icons/react/dist/csr/Certificate'
import { Check } from '@phosphor-icons/react/dist/csr/Check'
import { CheckCircle } from '@phosphor-icons/react/dist/csr/CheckCircle'
import { CircleDashed } from '@phosphor-icons/react/dist/csr/CircleDashed'
import { ClockCounterClockwise } from '@phosphor-icons/react/dist/csr/ClockCounterClockwise'
import { DownloadSimple } from '@phosphor-icons/react/dist/csr/DownloadSimple'
import { EnvelopeSimple } from '@phosphor-icons/react/dist/csr/EnvelopeSimple'
import { Factory } from '@phosphor-icons/react/dist/csr/Factory'
import { FileText } from '@phosphor-icons/react/dist/csr/FileText'
import { FolderOpen } from '@phosphor-icons/react/dist/csr/FolderOpen'
import { GearSix } from '@phosphor-icons/react/dist/csr/GearSix'
import { GoogleDriveLogo } from '@phosphor-icons/react/dist/csr/GoogleDriveLogo'
import { House } from '@phosphor-icons/react/dist/csr/House'
import { Info } from '@phosphor-icons/react/dist/csr/Info'
import { LinkSimple } from '@phosphor-icons/react/dist/csr/LinkSimple'
import { List } from '@phosphor-icons/react/dist/csr/List'
import { MagnifyingGlass } from '@phosphor-icons/react/dist/csr/MagnifyingGlass'
import { Package } from '@phosphor-icons/react/dist/csr/Package'
import { Pause } from '@phosphor-icons/react/dist/csr/Pause'
import { Play } from '@phosphor-icons/react/dist/csr/Play'
import { Plus } from '@phosphor-icons/react/dist/csr/Plus'
import { SealCheck } from '@phosphor-icons/react/dist/csr/SealCheck'
import { ShoppingCart } from '@phosphor-icons/react/dist/csr/ShoppingCart'
import { SignOut } from '@phosphor-icons/react/dist/csr/SignOut'
import { Truck } from '@phosphor-icons/react/dist/csr/Truck'
import { UploadSimple } from '@phosphor-icons/react/dist/csr/UploadSimple'
import { UsersThree } from '@phosphor-icons/react/dist/csr/UsersThree'
import { Warning } from '@phosphor-icons/react/dist/csr/Warning'
import { WarningCircle } from '@phosphor-icons/react/dist/csr/WarningCircle'
import { X } from '@phosphor-icons/react/dist/csr/X'

/** What each icon is for in this app. Screens name the purpose, never the drawing. */
const ICONS = {
  overview: House,
  approvals: SealCheck,
  cases: FolderOpen,
  orders: Truck,
  payments: Bank,
  stock: Package,
  capacity: Factory,
  procurement: ShoppingCart,
  records: Certificate,
  knowledge: BookOpenText,
  team: UsersThree,
  audit: ClockCounterClockwise,
  settings: GearSix,
  link: LinkSimple,
  file: FileText,
  back: ArrowLeft,
  forward: ArrowRight,
  previous: CaretLeft,
  next: CaretRight,
  up: CaretUp,
  down: CaretDown,
  sort: CaretUpDown,
  check: Check,
  close: X,
  menu: List,
  plus: Plus,
  search: MagnifyingGlass,
  download: DownloadSimple,
  upload: UploadSimple,
  drive: GoogleDriveLogo,
  leave: SignOut,
  mail: EnvelopeSimple,
  play: Play,
  pause: Pause,
  success: CheckCircle,
  warning: Warning,
  danger: WarningCircle,
  info: Info,
  neutral: CircleDashed,
} as const

export type IconName = keyof typeof ICONS

type Props = { name: IconName; weight?: IconWeight } & SvgIconProps

/** The app's only door to the icon library (Phosphor). */
export function Icon({ name, weight = 'regular', ...props }: Props) {
  return (
    <SvgIcon
      component={ICONS[name]}
      inheritViewBox
      weight={weight}
      aria-hidden={props.titleAccess ? undefined : 'true'}
      {...props}
    />
  )
}
