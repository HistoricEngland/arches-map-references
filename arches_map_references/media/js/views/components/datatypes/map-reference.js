define([
	'jquery',
	'knockout',
	'widgets',
	'templates/views/components/datatypes/map-reference.htm',
], function($, ko, widgets, mapReferenceDatatypeTemplate) {
	const name = 'map-reference-datatype-config';
	const MAX_RETRY_ATTEMPTS = 6;
	const RETRY_DELAY_MS = 250;
	let cardRefreshHandle = null;

	const normalizeGridReferenceName = function(value) {
		return (value || '').toString().trim().toLowerCase();
	};

	const widgetNameForGridReference = function(gridReferenceName, gridReferenceOptions) {
		const normalizedGridReferenceName = normalizeGridReferenceName(ko.unwrap(gridReferenceName));
		if (!normalizedGridReferenceName) {
			return 'basic-map-reference';
		}

		const options = ko.unwrap(gridReferenceOptions) || [];
		const selectedOption = options.find(function(option) {
			return option && normalizeGridReferenceName(option.id) === normalizedGridReferenceName;
		});

		if (selectedOption && selectedOption.id) {
			return normalizeGridReferenceName(selectedOption.id).replace(/_/g, '-');
		}

		return normalizedGridReferenceName.replace(/_/g, '-');
	};

	const findWidgetIdByName = function(widgetName) {
		const normalizedWidgetName = normalizeGridReferenceName(widgetName);
		const match = Object.entries(widgets || {}).find(function(entry) {
			const widget = entry[1] || {};
			const normalizedName = normalizeGridReferenceName(widget.name);
			const normalizedDatatype = normalizeGridReferenceName(widget.datatype);
			return normalizedName === normalizedWidgetName || normalizedDatatype === normalizedWidgetName;
		});

		return match ? match[0] : null;
	};

	const getNodeGroupId = function(card) {
		if (!card) {
			return null;
		}

		if (card.nodegroup_id !== undefined) {
			return ko.unwrap(card.nodegroup_id);
		}

		if (card.nodegroupid !== undefined) {
			return ko.unwrap(card.nodegroupid);
		}

		return null;
	};

	const getCardWidgets = function(card) {
		if (!card) {
			return [];
		}

		if (typeof card.widgets === 'function') {
			return card.widgets();
		}

		if (card.model && typeof card.model.widgets === 'function') {
			return card.model.widgets();
		}

		return [];
	};

	const getWidgetNodeId = function(widget) {
		if (!widget) {
			return null;
		}

		if (widget.node_id !== undefined) {
			return ko.unwrap(widget.node_id);
		}

		return null;
	};

	const setWidgetId = function(widget, widgetId) {
		if (!widget || !widgetId) {
			return false;
		}

		if (typeof widget.widget_id === 'function') {
			if (ko.unwrap(widget.widget_id) === widgetId) {
				return false;
			}
			widget.widget_id(widgetId);
			return true;
		}

		if (widget.widget_id === widgetId) {
			return false;
		}

		widget.widget_id = widgetId;
		return true;
	};

	const flattenCardTree = function(cards, flat) {
		(ko.unwrap(cards) || []).forEach(function(card) {
			flat.push(card);
			if (card && typeof card.cards === 'function') {
				flattenCardTree(card.cards(), flat);
			}
		});
		return flat;
	};

	const getGraphDesignerRoot = function() {
		if (typeof document === 'undefined' || typeof ko.contextFor !== 'function') {
			return null;
		}

		const boundElements = document.querySelectorAll('[data-bind]');
		for (let i = 0; i < boundElements.length; i += 1) {
			const context = ko.contextFor(boundElements[i]);
			if (context && context.$root && context.$root.cardTree) {
				return context.$root;
			}
		}

		return null;
	};

	const getCardsFromGraphDesignerContext = function() {
		const root = getGraphDesignerRoot();
		if (root && root.cardTree && typeof root.cardTree.topCards === 'function') {
			return flattenCardTree(root.cardTree.topCards(), []);
		}

		return [];
	};

	const getSelectedCardFromGraphDesignerContext = function() {
		const root = getGraphDesignerRoot();
		if (!root || typeof root.selectedCard !== 'function') {
			return null;
		}

		return root.selectedCard() || null;
	};

	const triggerCardDesignerRefresh = function() {
		const root = getGraphDesignerRoot();
		if (!root || !root.cardTree || typeof root.cardTree.selection !== 'function') {
			return;
		}

		const currentSelection = root.cardTree.selection();
		if (!currentSelection || currentSelection === 'root') {
			return;
		}

		// Force the card to re-mount by cycling the selection through null.
		// This ensures the card component is fully recreated, forcing the widget
		// manager to re-read the widget data and re-render the dropdown.
		root.cardTree.selection(null);
		
		if (cardRefreshHandle) {
			clearTimeout(cardRefreshHandle);
		}
		
		// Wait for the null assignment to be processed by Knockout
		cardRefreshHandle = setTimeout(function() {
			cardRefreshHandle = null;
			const latestRoot = getGraphDesignerRoot();
			if (!latestRoot || !latestRoot.cardTree || typeof latestRoot.cardTree.selection !== 'function') {
				return;
			}
			
			// Restore selection to force card re-render
			if (latestRoot.cardTree.selection() === null) {
				latestRoot.cardTree.selection(currentSelection);
			}
		}, 50);
	};

	const getCardsFromGraphModel = function(node) {
		if (node && node.graph && node.graph.get) {
			const graphCards = node.graph.get('cards');
			if (typeof graphCards === 'function' || ko.isObservable(graphCards)) {
				const unwrappedGraphCards = ko.unwrap(graphCards) || [];
				if (unwrappedGraphCards.length > 0) {
					return unwrappedGraphCards;
				}
			}
		}

		return [];
	};

	const getCandidateCards = function(node) {
		// Card tree cards contain live CardWidgetModel observables used by the template renderer.
		const candidates = [];
		const addCandidate = function(card) {
			if (!card) {
				return;
			}
			if (!candidates.includes(card)) {
				candidates.push(card);
			}
		};

		const selectedCard = getSelectedCardFromGraphDesignerContext();
		addCandidate(selectedCard);

		const designerCards = getCardsFromGraphDesignerContext();
		designerCards.forEach(addCandidate);

		// Only fall back to graph model cards when graph designer card tree context
		// is unavailable. Graph model cards are plain objects and are not reactive.
		if (candidates.length === 0) {
			const graphCards = getCardsFromGraphModel(node);
			graphCards.forEach(addCandidate);
		}

		return candidates;
	};

	const updateAssignedWidget = function(node, gridReferenceName, gridReferenceOptions) {
		const cards = getCandidateCards(node);
		let card = null;
		let widget = null;

		for (let i = 0; i < cards.length; i += 1) {
			const candidateCard = cards[i];
			const candidateWidget = getCardWidgets(candidateCard).find(function(candidate) {
				return getWidgetNodeId(candidate) === node.nodeid && typeof candidate.widget_id === 'function';
			});

			if (candidateWidget) {
				card = candidateCard;
				widget = candidateWidget;
				break;
			}
		}

		if (!card || !widget) {
			return false;
		}

		const proposedWidgetName = widgetNameForGridReference(gridReferenceName, gridReferenceOptions);
		const widgetId = findWidgetIdByName(proposedWidgetName);

		if (!widgetId) {
			return false;
		}

		const updated = setWidgetId(widget, widgetId);
		if (!updated) {
			return true; // already correct, no change
		}

		// Patch the raw widget data on the CardModel's Backbone attributes so that
		// updateNode() (called after node.save()) creates the replacement CardWidgetModel
		// with the correct widget_id rather than resetting to the server's original value.
		const rawWidgets = card.model &&
			card.model.attributes &&
			card.model.attributes.data &&
			card.model.attributes.data.widgets;
		if (Array.isArray(rawWidgets)) {
			const rawWidget = rawWidgets.find(function(w) {
				return w && w.node_id === node.nodeid;
			});
			if (rawWidget) {
				rawWidget.widget_id = widgetId;
			}
		}

		// Also patch sourceData and _attributes (same reference in most cases, but guard both).
		[card.model && card.model.sourceData, card.model && card.model._attributes].forEach(function(attrSource) {
			if (attrSource && attrSource.data && Array.isArray(attrSource.data.widgets) && attrSource.data.widgets !== rawWidgets) {
				const w = attrSource.data.widgets.find(function(w) { return w && w.node_id === node.nodeid; });
				if (w) { w.widget_id = widgetId; }
			}
		});

		// Directly trigger chosen:updated on the select element bound to this widget's widget_id,
		// as a reliable fallback in case the binding subscription doesn't fire.
		$('select[data-bind*="widget_id"]').each(function() {
			var ctx = ko.contextFor(this);
			if (ctx && ctx.$data === widget) {
				$(this).trigger('chosen:updated');
			}
		});

		if (card.widgets && typeof card.widgets.valueHasMutated === 'function') {
			card.widgets.valueHasMutated();
		}

		if (card.model && typeof card.model.widgets === 'function' && typeof card.model.widgets.valueHasMutated === 'function') {
			card.model.widgets.valueHasMutated();
		}

		if (typeof card.selected === 'function' && typeof card.selected.valueHasMutated === 'function') {
			card.selected.valueHasMutated();
		}

		triggerCardDesignerRefresh();

		return card; // return updated card so caller can reset baseline if needed
	};

	const viewModel = function(params) {
		this.search = params.search;

		if (!this.search) {
			const configuredGridReferenceName = params.config.grid_reference_name;
			const configuredGridReferenceOptions = params.config.available_grid_references;

			this.node = params;
			this.gridReferenceName = ko.isObservable(configuredGridReferenceName)
				? configuredGridReferenceName
				: ko.observable(configuredGridReferenceName);

			if (!ko.isObservable(configuredGridReferenceName)) {
				params.config.grid_reference_name = this.gridReferenceName;
			}

			this.gridReferenceOptions = ko.observableArray(
				(ko.unwrap(configuredGridReferenceOptions) || []).map(function(option) {
					return {
						id: option.id,
						text: option.text,
					};
				})
			);

			let retryHandle = null;

			// After an init sync, reset the card model's dirty baseline so correcting
			// a widget mismatch on page load doesn't appear as a user edit.
			const resetCardBaseline = function(card) {
				const cardModel = (card && card.model) || card;
				if (cardModel && typeof cardModel._card === 'function' && typeof cardModel.toJSON === 'function') {
					cardModel._card(JSON.stringify(cardModel.toJSON()));
				}
			};

			const scheduleRetry = function(attempt) {
				if (retryHandle || attempt >= MAX_RETRY_ATTEMPTS) {
					return;
				}

				retryHandle = setTimeout(function() {
					retryHandle = null;
					const result = updateAssignedWidget(params, this.gridReferenceName(), this.gridReferenceOptions);
					if (result === false) {
						scheduleRetry(attempt + 1);
					} else if (result && result !== true) {
						resetCardBaseline(result);
					}
				}.bind(this), RETRY_DELAY_MS);
			}.bind(this);

			const applySelectedTemplate = function(gridReferenceName) {
				const result = updateAssignedWidget(params, gridReferenceName, this.gridReferenceOptions);
				if (result === false) {
					scheduleRetry(0);
				} else if (result && result !== true) {
					resetCardBaseline(result);
				}
			}.bind(this);

			if (!this.gridReferenceName()) {
				this.gridReferenceName('basic_map_reference');
			}

			// Initial sync: correct any widget mismatch without marking the card dirty.
			applySelectedTemplate(this.gridReferenceName());

			// Immediately update the Card Designer widget template when the user changes
			// the grid reference type. The card selection cycle in updateAssignedWidget
			// forces the widget manager to re-render with the new widget.
			this.gridReferenceName.subscribe(function(value) {
				applySelectedTemplate(value);
			});

			if (ko.isObservable(configuredGridReferenceOptions)) {
				configuredGridReferenceOptions.subscribe(function(options) {
					this.gridReferenceOptions((options || []).map(function(option) {
						return {
							id: option.id,
							text: option.text,
						};
					}));
					applySelectedTemplate(this.gridReferenceName());
				}.bind(this));
			}
		}
	};

	ko.components.register(name, {
		viewModel: viewModel,
		template: mapReferenceDatatypeTemplate,
	});

	return name;
});