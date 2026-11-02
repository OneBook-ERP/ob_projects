<template>
	<section aria-labelledby="manager-dashboard" class="flex flex-col gap-6">
		<header class="flex flex-wrap items-baseline justify-between gap-2 border-t border-outline-gray-2 pt-6">
			<h2 id="manager-dashboard" class="text-lg-semibold text-ink-gray-9">Across the teams</h2>
			<span class="text-sm text-ink-gray-5">Every team, every person, every client with open work</span>
		</header>

		<ErrorState v-if="dashboard.status === 'error'" :error="dashboard.error" @retry="dashboard.reload" />
		<SkeletonList v-else-if="dashboard.status === 'loading'" :rows="4" />
		<template v-else-if="dashboard.data">
			<TeamStatus :teams="dashboard.data.teams" :unassigned="dashboard.data.unassigned" />
			<PeopleToday :people="dashboard.data.people" />
			<StuckWork :tasks="dashboard.data.stuck" :total="dashboard.data.stuck_total" />
			<ClientInsight :clients="dashboard.data.clients" :show-money="dashboard.data.show_money" />
		</template>
	</section>
</template>

<script setup>
import ErrorState from '@/components/ui/ErrorState.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import ClientInsight from '@/components/home/ClientInsight.vue'
import PeopleToday from '@/components/home/PeopleToday.vue'
import StuckWork from '@/components/home/StuckWork.vue'
import TeamStatus from '@/components/home/TeamStatus.vue'
import { onChange } from '@/realtime'
import { useQuery } from '@/composables/useQuery'

const dashboard = useQuery('ob_projects.api.dashboard.get_manager_dashboard')
onChange('task', dashboard.reload)
onChange('day', dashboard.reload)
</script>
