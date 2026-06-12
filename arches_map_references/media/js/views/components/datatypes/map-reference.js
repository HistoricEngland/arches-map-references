define([
	'knockout',
	'widgets',
	'templates/views/components/datatypes/map-reference.htm',
], function(ko, widgets, mapReferenceDatatypeTemplate) {
	const name = 'map-reference-datatype-config';
	const widgetNameForGridReference = function(gridReferenceName) {
		if (!gridReferenceName) {
			return 'basic-map-reference';
		}

		return gridReferenceName.replace(/_/g, '-');
	};

	const findWidgetIdByName = function(widgetName) {
		const match = Object.entries(widgets || {}).find(function(entry) {
			return entry[1].name === widgetName;
		});

		return match ? match[0] : null;
	};

	const updateAssignedWidget = function(node, gridReferenceName) {
		const nodeGroupId = ko.unwrap(node.nodeGroupId || node.nodegroup_id);
		const cards = node.graph && node.graph.get('cards') ? node.graph.get('cards')() : [];
		const card = cards.find(function(candidateCard) {
			return ko.unwrap(candidateCard.nodegroup_id) === nodeGroupId;
		});

		if (!card) {
			return;
		}

		const widget = card.widgets().find(function(candidateWidget) {
			return ko.unwrap(candidateWidget.node_id) === node.nodeid;
		});

		if (!widget) {
			return;
		}

		const widgetId = findWidgetIdByName(widgetNameForGridReference(gridReferenceName));
		if (!widgetId || ko.unwrap(widget.widget_id) === widgetId) {
			return;
		}

		widget.widget_id(widgetId);
		if (typeof card._card === 'function') {
			card._card(JSON.stringify(card.toJSON()));
		}
	};

	const viewModel = function(params) {
		this.search = params.search;

		if (!this.search) {
			this.node = params;
			this.gridReferenceName = params.config.grid_reference_name;
			this.gridReferenceOptions = ko.observableArray(
				(params.config.available_grid_references() || []).map(function(option) {
					return {
						id: option.id,
						text: option.text,
					};
				})
			);

			if (!this.gridReferenceName()) {
				this.gridReferenceName('basic_map_reference');
			}

			updateAssignedWidget(params, this.gridReferenceName());
			this.gridReferenceName.subscribe(function(value) {
				updateAssignedWidget(params, value);
			});
		}
	};

	ko.components.register(name, {
		viewModel: viewModel,
		template: mapReferenceDatatypeTemplate,
	});

	return name;
});
