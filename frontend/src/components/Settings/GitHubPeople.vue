<template>
	<section class="flex flex-col gap-3 border-t border-outline-gray-2 pt-4" aria-labelledby="github-people">
		<div>
			<h3 id="github-people" class="text-base-semibold text-ink-gray-9">People on GitHub</h3>
			<p class="text-sm text-ink-gray-5">
				A person's GitHub username puts their commits under their name and assigns them the issues of the tasks they are on.
				It is the <b>GitHub Username</b> field on their Employee record.
			</p>
		</div>

		<AsyncState :status="people.status" :error="people.error" @retry="people.reload">
			<template v-if="people.data">
				<div v-if="people.data.unmatched.length" class="flex flex-col gap-2 rounded-5 bg-surface-amber-1 px-3 py-2" role="status">
					<p class="text-sm-medium text-ink-amber-6">Committing, but not matched to anyone (last {{ people.data.days }} days)</p>
					<ul class="flex flex-col gap-1.5">
						<li v-for="row in people.data.unmatched" :key="row.login" class="flex flex-wrap items-center gap-2 text-sm">
							<a :href="`https://github.com/${row.login}`" target="_blank" rel="noopener" class="w-40 truncate font-medium text-ink-gray-9 hover:underline">{{ row.login }}</a>
							<span class="w-24 text-xs tabular-nums text-ink-gray-6">{{ row.commits }} {{ row.commits === 1 ? 'commit' : 'commits' }}</span>
							<div class="w-56">
								<Picker :model-value="null" :options="employeeOptions" placeholder="This is…" :aria-label="`Who is ${row.login}`" @update:model-value="(employee) => save(employee, row.login)" />
							</div>
						</li>
					</ul>
				</div>

				<ul class="divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-2">
					<li v-for="row in people.data.people" :key="row.employee" class="flex flex-wrap items-center gap-3 px-3 py-2">
						<UserAvatar :person="row.person || { full_name: row.full_name }" />
						<div class="min-w-36 flex-1">
							<p class="truncate text-sm text-ink-gray-9">{{ row.full_name }}</p>
							<p v-if="row.designation" class="truncate text-xs text-ink-gray-5">{{ row.designation }}</p>
						</div>
						<div class="w-48">
							<TextInput
								:model-value="drafts[row.employee] ?? row.github_username ?? ''"
								placeholder="GitHub username"
								:aria-label="`GitHub username for ${row.full_name}`"
								@update:model-value="(value) => (drafts[row.employee] = value)"
								@keydown.enter="commit(row)"
								@blur="commit(row)"
							/>
						</div>
						<span class="w-24 text-right text-xs tabular-nums text-ink-gray-5">
							<template v-if="row.github_username">{{ row.commits ? `${row.commits} commits` : 'No commits' }}</template>
							<template v-else>Not set</template>
						</span>
					</li>
				</ul>
			</template>
		</AsyncState>
	</section>
</template>

<script setup>
import { computed, reactive } from 'vue'
import { TextInput } from 'frappe-ui'
import AsyncState from '@/components/ui/AsyncState.vue'
import Picker from '@/components/ui/Picker.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { showToast } from '@/utils/toast'

const people = useQuery('ob_projects.api.github.get_github_people')
const drafts = reactive({})

// Anyone not yet matched can be the one behind an unknown login.
const employeeOptions = computed(() =>
	(people.data?.people || []).filter((row) => !row.github_username).map((row) => ({ label: row.full_name, value: row.employee })),
)

function commit(row) {
	const value = drafts[row.employee]
	if (value === undefined || value.trim() === (row.github_username || '')) return
	save(row.employee, value.trim())
}

async function save(employee, login) {
	if (!employee) return
	try {
		people.setData(await call('ob_projects.api.github.save_github_username', { employee, github_username: login || null }))
		delete drafts[employee]
		showToast({ title: login ? `Matched ${login}` : 'GitHub username cleared', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the username", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}
</script>
