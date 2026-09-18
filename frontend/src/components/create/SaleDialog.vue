<template>
	<Dialog v-model="open" :options="{ title: 'What was sold', size: 'xl' }">
		<template #body-content>
			<AsyncState :status="sale.status" :error="sale.error" @retry="sale.reload">
				<form v-if="sale.data" class="flex flex-col gap-4" @submit.prevent>
					<p class="text-base text-ink-gray-6">
						{{ sale.data.project_name }} · {{ sale.data.customer || 'No client' }}
					</p>

					<div class="grid gap-3 sm:grid-cols-3">
						<FormControl
							type="select"
							label="Billing"
							:model-value="form.billing_type"
							:options="BILLING_TYPES"
							:disabled="!sale.data.can_manage"
							@update:model-value="(value) => (form.billing_type = value)"
						/>
						<FormControl v-model="form.agreed_hours" type="number" min="0" step="0.5" label="Agreed hours" :disabled="!sale.data.can_manage" />
						<FormControl v-model="form.contract_value" type="number" min="0" step="1" label="Contract value" :disabled="!sale.data.can_manage" />
					</div>

					<p class="text-sm text-ink-gray-5">
						<template v-if="hourlyValue">An hour of this project is worth {{ money(hourlyValue) }}.</template>
						<template v-else>Record the hours and the value to see what an hour is worth.</template>
					</p>

					<section v-if="sale.data.orders.length" class="flex flex-col gap-1">
						<h3 class="text-sm font-medium uppercase tracking-wide text-ink-gray-5">Sales Orders</h3>
						<ul class="flex flex-col divide-y divide-outline-gray-1 rounded-md border border-outline-gray-2">
							<li v-for="order in sale.data.orders" :key="order.name" class="flex flex-wrap items-center gap-2 px-3 py-2">
								<a :href="`/app/sales-order/${order.name}`" target="_blank" rel="noopener" class="text-base text-ink-gray-9 hover:underline">
									{{ order.name }}
								</a>
								<Chip :label="order.docstatus === 1 ? order.status : 'Draft'" :tone="order.docstatus === 1 ? 'green' : 'gray'" />
								<span class="ml-auto tabular-nums text-ink-gray-7">{{ money(order.grand_total) }}</span>
							</li>
						</ul>
					</section>
				</form>
			</AsyncState>
		</template>
		<template #actions>
			<div class="flex items-center justify-end gap-2">
				<Button label="Close" @click="open = false" />
				<Button v-if="sale.data?.can_manage" label="Save agreement" :loading="saving" @click="save" />
				<Button
					v-if="sale.data?.can_manage"
					variant="solid"
					label="Raise Sales Order"
					:disabled="!canSell"
					:loading="selling"
					@click="raise"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import { call } from '@/api'
import { showToast } from '@/utils/toast'
import { useQuery } from '@/composables/useQuery'

const BILLING_TYPES = [
	{ label: 'Fixed price', value: 'Fixed Price' },
	{ label: 'Time and materials', value: 'Time and Materials' },
]

const props = defineProps({ project: { type: String, default: null } })
const emit = defineEmits(['saved'])
const open = defineModel('open', { type: Boolean, default: false })

const form = reactive({ billing_type: 'Fixed Price', agreed_hours: '', contract_value: '' })
const saving = ref(false)
const selling = ref(false)

const sale = useQuery('ob_projects.api.sales.get_sale', () => ({ project: props.project }), {
	enabled: () => Boolean(props.project && open.value),
})

watch(
	() => sale.data,
	(data) => {
		if (!data) return
		Object.assign(form, {
			billing_type: data.billing_type || 'Fixed Price',
			agreed_hours: data.agreed_hours || '',
			contract_value: data.contract_value || '',
		})
	},
	{ immediate: true },
)

const hourlyValue = computed(() =>
	Number(form.agreed_hours) && Number(form.contract_value)
		? Number(form.contract_value) / Number(form.agreed_hours)
		: 0,
)
const canSell = computed(() => hourlyValue.value > 0 && sale.data?.customer)

function money(value) {
	return new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(Number(value) || 0)
}

async function save() {
	saving.value = true
	try {
		sale.setData(
			await call('ob_projects.api.sales.save_agreement', {
				project: props.project,
				billing_type: form.billing_type,
				agreed_hours: Number(form.agreed_hours) || 0,
				contract_value: Number(form.contract_value) || 0,
			}),
		)
		emit('saved')
		showToast({ title: 'Agreement saved', icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't save the agreement", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}

async function raise() {
	selling.value = true
	try {
		await save()
		sale.setData(await call('ob_projects.api.sales.create_sales_order', { project: props.project, submit: true }))
		emit('saved')
		showToast({ title: 'Sales Order raised', icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't raise the Sales Order", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		selling.value = false
	}
}
</script>
