odoo.define('custom_user_audit.ActionMenus', function (require) {
    "use strict";

    const ActionMenus = require('web.ActionMenus');
    const DropdownMenuItem = require('web.DropdownMenuItem');
    const Dialog = require('web.Dialog');

    const core = require('web.core');
    const session = require('web.session');

    const _t = core._t;
    const qweb = core.qweb;
    
    
    class UserAuditMenu extends DropdownMenuItem {
    	
    	 async _onUserAuditMenulick() {
    		 const resID = this.props.activeIds[0];
    		 const record_info_data = await this.rpc({
    			 route : '/custom_user_audit/record_info',
    			 params : {
    				 model : this.env.action.res_model, 
        			 record_id : resID, 
    			 },    			 
    			 context : this.props.context
    		 });
    		 this._show_record_info(record_info_data);
    	 }
    	 
		 _onUpdateLogs () {
			 const resID = this.props.activeIds[0];
			 const reference = _.str.sprintf('%s,%s', this.env.action.res_model, resID);
			 const action = {
						name: 'Audit Log Detail',
			            res_model: 'audit.log.detail',
			            domain : [['reference', '=', reference]],
			            views: [[false, 'list']],
			            type: 'ir.actions.act_window',
			            view_type: 'form',
			            view_mode: 'tree,form',
					};
			 this.trigger('do-action', {action: action});
	   }
    	 
	   _onMailTrackingValues () {
			const activeId = this.props.activeIds[0];
			const reference = _.str.sprintf('%s,%s', this.env.action.res_model, activeId);
			const action = {
    				name: 'Chatter Logs',
    	            res_model: 'mail.tracking.value',
    	            domain : [['reference', '=', reference]],
    	            views: [[false, 'list']],
    	            type: 'ir.actions.act_window',
    	            view_type: 'form',
    	            view_mode: 'tree,form',
    	            context : {
    	            	tree_view_ref : 'custom_user_audit.view_mail_tracking_value_tree'
    	            }
    			};
			this.trigger('do-action', {action: action});
		}
    		
    	 _onAllLogs () {
			const activeId = this.props.activeIds[0];
			const action = {
    				name: 'Audit Log',
    	            res_model: 'audit.log',
    	            domain : [['model_id.model', '=', this.env.action.res_model], ['record_id','=', activeId]],
    	            views: [[false, 'list'], [false, 'form']],
    	            type: 'ir.actions.act_window',
    	            view_type: 'form',
    	            view_mode: 'tree,form',
    			};
			this.trigger('do-action', {action: action});
    	 }
    	 
    	 _show_record_info (data) {
    		const self = this;
    		const resID = this.props.activeIds[0];
	        var buttons = [
	        	{
	        		text: _t("Ok"), 
	        		close: true,
	        		classes: 'btn-primary',
	        	}
	        ];
	        
	        if (odoo.debug && !data.xmlid && session.is_system) {
	        	buttons.push({
	        		text : _t("Create XML ID"), 
	        		close: true,
	        		click : function () {	        			    		        	
	        			const action = {
		        				name: 'XML ID',
		        	            res_model: 'ir.model.data',
		        	            res_id : 0,        		        	            
		        	            views: [[false, 'form']],
		        	            type: 'ir.actions.act_window',
		        	            view_type: 'form',
		        	            view_mode: 'form',
		        	            context : {
		        	            	'default_name' : data.suggest_xmlid,
		        	            	'default_model' : self.env.action.res_model,
		        	            	'default_module' : '_',
		        	            	'default_res_id' : data.id
		        	            }
		        			};
	        			self.trigger('do-action', {action: action});
	        		}
	        	});
	        }
	        
	        if (odoo.debug && data.xmlid && session.is_system) {
	        	buttons.push({
	        		text : _t("XML ID"), 
	        		close: true,
	        		click : function () {
	        			const action = {
		        				name: 'XML ID',
		        	            res_model: 'ir.model.data',
		        	            res_id : data.xmlid_id,        		        	            
		        	            views: [[false, 'form']],
		        	            type: 'ir.actions.act_window',
		        	            view_type: 'form',
		        	            view_mode: 'form',
		        			};
	        			self.trigger('do-action', {action: action});
	        		}
	        	});
	        }        		        
	        if (data.update_log_count > 0) {
	        	buttons.push({
	                text: _.str.sprintf('%s (%s)', _t("Update Logs"), data.update_log_count),
	                close: true,
	                click: self._onUpdateLogs.bind(self),
	            });
	        }
	        if (data.tracking_value_count > 0) {
	        	buttons.push({
	                text: _.str.sprintf('%s (%s)', _t("Chatter Logs"), data.tracking_value_count),
	                close: true,
	                click: self._onMailTrackingValues.bind(self),
	            });
	        }
	        		        
	        if (data.log_count > 0) {
	        	buttons.push({
	                text: _.str.sprintf('%s (%s)', _t("All Logs"), data.log_count),
	                close: true,
	                click: self._onAllLogs.bind(self),
	            });
	        }
	                		       
	        var dialog = new Dialog(self, {
                title: _t("Record Info"),
                size: data.lines.length > 1 ? 'large' : 'medium',
                buttons : buttons,
                $content: qweb.render('custom_user_audit.record_info', {
                	data : data,
                	session : session
                })
            });
	        
	        dialog.open();
	        
	        $.when(dialog._opened).then(function (){
	        	var $clipboardBtn = dialog.$('.btn-copy-xmlid');
	            $clipboardBtn.tooltip({title: _t('Copied !'), trigger: 'manual', placement: 'right'});
	            
	        	var clipboard = new ClipboardJS('.btn-copy-xmlid', {
					container : dialog.$modal[0]
				});
				
				clipboard.on('success', function(e) {
					_.defer(function () {
		                $clipboardBtn.tooltip('show');
		                _.delay(function () {
		                    $clipboardBtn.tooltip('hide');
		                }, 800);
		            });
				});
	        });        				
    		 
    	 }
    }
    
    UserAuditMenu.template = 'UserAuditMenu';
    
    ActionMenus.registry.add('user-audit-menu', {
        Component: UserAuditMenu,
        getProps(parentProps) {
            return {
                activeIds: parentProps.activeIds,
                context: parentProps.context,
            };
        },
        
    });

    return UserAuditMenu;
    
    
});