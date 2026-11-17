import type {PluginContribution} from '@/contrib/plugin'
declare const plugin: {
 id: string
 name: string
 register(context: {register: (contribution: PluginContribution) => unknown}): void
}
export default plugin
