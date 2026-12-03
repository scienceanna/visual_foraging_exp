import random
from trial import *

class Block():
    def __init__(self, label, condition_labels, n_trials_per_cond, group, intro_text, number_text, outro_text, practice, es, response_file, response_column):
        
        self.label = label
        self.intro_text = intro_text
        self.number_text = number_text
        self.outro_text = outro_text
        self.block_found = 0
        self.block_score = 0
        self.response_text = ''
        self.response_file = response_file
        self.response_column = response_column
        self.practice = practice
        # a flag for block completion
        self.block_complete = False
        
        n_trials_per_cond = int(n_trials_per_cond)

        # we need to split up conditions (each block may contain multiple!)
        self.condition_labels = condition_labels.split("-")
        
        # now, we need to go get the conditions that match the condition labels
        self.conditions = es.conditions[es.conditions["label"].isin(self.condition_labels)]

        # if we feed multiple conditions into a block, do 
        # we always want to randomise the trial order? At the moment, this is what is happening

        # make a load of trials
        self.trials = []

        for cidx in range(0, len(self.conditions)):
            for trl in range(0, n_trials_per_cond):
                self.trials.append(Trial(trl, self.conditions.iloc[[cidx]], self.label, es))

        print("created " + str(len(self.trials)) + " trials!")

        # shuffle trials
        random.shuffle(self.trials)

    def run(self, es):

        # before we run check is there is an associated practice block
        if self.practice != "none":
            # find the practice block with matching label!
            for pblk in es.pblocks:
                if pblk.label == self.practice:
                    pblk.run(es)

        self.display_intro_block(es)
        self.display_number_to_remember(es)

        for trial in self.trials:
            
            if self.block_complete == True:
                trial.complete = True
            
            while trial.complete == False: 
                # fixation cross
                es.fixation.draw()
                es.win.flip()
                # Press before beginning (or do we want a specific wait time?)
                #event.waitKeys(keyList=['space'])
                core.wait(2)
                final_found, final_score, self.block_complete = trial.run(es, self.block_score, self.block_complete)
                self.block_found = self.block_found + final_found
                self.block_score = self.block_score + final_score

                if trial.attempts > 5:
                    # this person is a muppet, let's move on
                    trial.complete = True
                

        self.give_response(es)
        self.display_outro_block(es)

    def display_intro_block(self, es):

        intro_text = visual.TextStim(es.win, self.intro_text, units = 'pix', height = 32)
        intro_text.draw()

        es.win.flip()
        event.waitKeys(keyList=['space'])
        es.win.flip()
        
    def display_number_to_remember(self, es):

        number_text = visual.TextStim(es.win, self.number_text, units = 'pix', height = 32)
        number_text.draw()

        es.win.flip()
        core.wait(1)
        es.win.flip()
        
    def give_response(self, es):

        #response_text = visual.TextStim(es.win, "Please type the number you remember", units = 'pix', height = 32)
        #response_text.draw()
        
        textstimlike=visual.TextBox2(
        win=es.win,
        text='',
        editable = True)
        
        while True:
            textstimlike.draw()
            es.win.flip()
            keys = event.getKeys()
            
            if 'return' in keys:
                self.response_text = textstimlike.text.replace('\r', '').replace('\n', '')
                es.save_block_response(self.response_file, self.response_column, self.response_text)
                break
        
        es.win.flip()

    def display_outro_block(self, es):

        outro_text = visual.TextStim(es.win, self.outro_text, units = 'pix', height = 32)
        outro_text.draw()
        
        if es.conditions["display_feedback"].iloc[0] == 'block_found':
            outro_text_2 = visual.TextStim(es.win, 'In this block, you found ' + str(self.block_found) + ' stimuli.', pos = (0,-150), units = 'pix', height = 50)
            outro_text_2.draw()
            
        if es.conditions["display_feedback"].iloc[0] == 'block_score':
            outro_text_2 = visual.TextStim(es.win, 'In this block, you scored ' + str(self.block_score) + ' points.', pos = (0,-150), units = 'pix', height = 50)
            outro_text_2.draw()
            
        es.win.flip()
        event.waitKeys(keyList=['space'])
        es.win.flip()
