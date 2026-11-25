classdef HTRProject < handle
    % Collection of HTR specimens and the common copper-plate ROI.
    properties
        schemaVersion = 1
        name = "Untitled Project"
        items = model.HTRItem.empty(1, 0)
        roi = model.ROISpec()
        normalizationMode = "rated_20C"
        referencePowerW = 60
        createdAt = ""
    end
    methods
        function obj = HTRProject(name)
            if nargin >= 1, obj.name = string(name); end
            obj.createdAt = string(datetime('now', 'TimeZone', 'UTC'));
        end
        function addItem(obj, item)
            if ~isa(item, 'model.HTRItem')
                error('HTRBench:InvalidItem', 'Project accepts model.HTRItem only.');
            end
            obj.items(end+1) = item;
        end
        function removeItem(obj, index)
            validateattributes(index, {'numeric'}, {'scalar','integer','positive','<=',numel(obj.items)});
            obj.items(index) = [];
        end
        function selected = selectedItems(obj)
            selected = obj.items([obj.items.selectedForCompare]);
        end
        function validate(obj)
            if obj.schemaVersion ~= 1
                error('HTRBench:SchemaVersion', 'Unsupported project schema version.');
            end
            obj.roi.validate();
            for k = 1:numel(obj.items), obj.items(k).validate(); end
            if ~ismember(string(obj.normalizationMode), ...
                    ["rated_20C","matched_instant_power","matched_total_energy"])
                error('HTRBench:InvalidProject', 'Unknown normalization mode.');
            end
        end
    end
end
