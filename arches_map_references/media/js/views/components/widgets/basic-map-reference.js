define([
	'knockout',
	'viewmodels/widget',
	'templates/views/components/widgets/basic-map-reference.htm'
], function(ko, WidgetViewModel, basicMapReferenceTemplate) {

	const viewModel = function(params) {
		params.configKeys = ['placeholder', 'width', 'maxLength', 'defaultValue', 'uneditable'];

		WidgetViewModel.apply(this, [params]);
		const self = this;

		this.disable = ko.computed(function() {
			return ko.unwrap(self.disabled) || ko.unwrap(self.uneditable);
		}, self);
	};

	return ko.components.register('basic-map-reference', {
		viewModel: viewModel,
		template: basicMapReferenceTemplate
	});
});
