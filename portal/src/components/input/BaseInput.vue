<script setup>
defineProps({
  /** Identificador único del input para vincular con el label. */
  id: {
    type: String,
    required: true,
  },
  /** Texto de la etiqueta superior. */
  label: {
    type: String,
    required: true,
  },
  /** Valor reactivo vinculado con v-model. */
  modelValue: {
    type: [String, Number],
    default: '',
  },
  /** Tipo de input HTML ('text', 'email', 'password', etc.). */
  type: {
    type: String,
    default: 'text',
  },
  /** Indicación de teclado que el navegador puede mostrar en dispositivos móviles. */
  inputmode: {
    type: String,
    default: undefined,
  },
  /** Atributo name del input. */
  name: {
    type: String,
    default: '',
  },
  /** Texto de ayuda dentro del campo vacío. */
  placeholder: {
    type: String,
    default: '',
  },
  /** Sugerencia de autocompletado del navegador. */
  autocomplete: {
    type: String,
    default: 'off',
  },
  /** Indica si el campo es obligatorio. */
  required: {
    type: Boolean,
    default: false,
  },
  /** Deshabilita la edición del campo. */
  disabled: {
    type: Boolean,
    default: false,
  },
  /** Mensaje de validación específico de este campo. */
  error: {
    type: String,
    default: '',
  },
})

const emit = defineEmits(['update:modelValue', 'blur'])
</script>

<template>
  <div>
    <label :for="id" class="block mb-1.5 text-sm font-medium text-gray-900">
      {{ label }}
    </label>
    <input
      :id="id"
      :value="modelValue"
      :type="type"
      :inputmode="inputmode"
      :name="name || id"
      :placeholder="placeholder"
      :autocomplete="autocomplete"
      :required="required"
      :disabled="disabled"
      :aria-invalid="Boolean(error)"
      class="min-h-11 bg-gray-50 border text-gray-900 text-sm rounded-lg focus:ring-2 block w-full p-2.5 disabled:cursor-not-allowed disabled:opacity-60"
      :class="
        error
          ? 'border-red-400 focus:ring-red-500 focus:border-red-500'
          : 'border-gray-300 focus:ring-blue-500 focus:border-blue-500'
      "
      @input="emit('update:modelValue', $event.target.value)"
      @blur="emit('blur', $event)"
    />
    <p v-if="error" class="mt-1 text-sm text-red-600">
      {{ error }}
    </p>
  </div>
</template>
