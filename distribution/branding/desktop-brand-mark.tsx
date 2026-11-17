import {cn} from '@/lib/utils'
import {useTheme} from '@/themes'

export function BrandMark({className,...props}:React.ComponentProps<'span'>) {
 const {renderedMode}=useTheme()
 const asset=renderedMode==='dark'?'sci-mark-white.svg':'sci-mark-black.svg'
 return <span className={cn('inline-flex size-14 shrink-0 items-center justify-center',className)} {...props}>
  <img alt="Agent Scientist" className="size-full object-contain" src={`${import.meta.env.BASE_URL}${asset}`}/>
 </span>
}
